# Tests for the trading session lifecycle (paper mode): signal ids on orders,
# marking paused sessions to market, Run again and the active-only portfolio.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v
#
# No database is needed: the database module is replaced by a stub.

import sys
import types
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

from modules.execution.models import Quote  # noqa: E402
from modules.trading.services.aggregation import build_portfolio_summary  # noqa: E402
from modules.trading.services.session_service import TradingSessionService  # noqa: E402

T0 = datetime(2026, 12, 7, 9, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


class FakeRepository:
    def __init__(self, status="running", positions=None):
        self.session = {
            "id": 7, "user_id": 1, "strategy_id": 3, "status": status,
            "principle": "trend_following", "timeframe": "1h",
            "instrument_id": 1, "instrument2_id": None,
            "parameters": {"fast": 20, "slow": 50},
            "initial_capital": 1000, "cash": 1000, "equity": 1000,
            "realized_pnl": 0, "unrealized_pnl": 0,
            "settings": {"takerFee": 0.1, "slippage": 0.0, "positionAllocation": 1.0},
            "created_at": T0 - 10 * HOUR,
        }
        self.positions = {p["instrument_id"]: p for p in (positions or [])}
        self.orders = []
        self.claims = {}
        self.created = []
        self.portfolio_updates = []

    def transaction(self):
        return nullcontext("tx")

    def get_session(self, session_id, user_id=None, conn=None, for_update=False):
        if int(session_id) != self.session["id"]:
            return None
        if user_id is not None and int(user_id) != self.session["user_id"]:
            return None
        return dict(self.session)

    def list_markable_sessions(self):
        if self.session["status"] in {"running", "paused"}:
            return [dict(self.session)]
        return []

    def claim_candle(self, session_id, timeframe, candle_timestamp, conn=None):
        key = (session_id, timeframe, candle_timestamp)
        if key in self.claims:
            return None
        self.claims[key] = 100 + len(self.claims)
        return self.claims[key]

    def get_positions(self, session_id, conn=None):
        return [dict(p) for p in self.positions.values()]

    def create_order(self, **order):
        self.orders.append(order)

    def create_trade(self, **trade):
        pass

    def upsert_position(self, **position):
        self.positions[position["instrument_id"]] = position

    def update_session_portfolio(self, session_id, **values):
        values.pop("conn", None)
        self.portfolio_updates.append(values)
        self.session.update(values)

    def create_session(self, **kwargs):
        self.created.append(kwargs)
        return {"id": 8, **kwargs}

    def list_trades(self, session_id):
        return []


def make_service(repo, signal="long"):
    service = TradingSessionService(
        repository=repo,
        strategy_repository=object(),
        market_data_repository=object(),
    )
    service._calculate_signal = lambda session, ts: {"signal": signal, "hedge_ratio": None}
    service._get_quote = lambda instrument_id: Quote(bid=99.5, ask=100.5)
    service._spread_rates = lambda session, *ids: {}
    return service


def complete_candle(service, open_price=100.0):
    closed = T0
    service._process_session_candle(
        dict(service.repository.session),
        "1h",
        1,
        closed,
        closed + HOUR,
        {"timestamp": closed + HOUR, "open": open_price},
    )


class SignalIdTests(unittest.TestCase):
    def test_order_carries_the_id_of_the_signal_that_caused_it(self):
        repo = FakeRepository()
        complete_candle(make_service(repo))

        self.assertEqual(len(repo.orders), 1)
        claim_id = repo.claims[(7, "1h", T0)]
        self.assertEqual(repo.orders[0]["signal_id"], claim_id)

    def test_the_same_candle_is_never_traded_twice(self):
        repo = FakeRepository()
        service = make_service(repo)
        complete_candle(service)
        complete_candle(service)

        self.assertEqual(len(repo.orders), 1)

    def test_manual_exit_has_no_signal_id(self):
        from modules.trading.services.execution_service import SessionExecutionService

        repo = FakeRepository(positions=[{
            "instrument_id": 1, "quantity": 2.0, "average_entry_price": 100.0,
            "current_price": 100.0, "realized_pnl": 0.0, "entry_fees": 0.0,
        }])
        SessionExecutionService(repo).execute_signal(
            repo.session, instrument_id=1, signal="exit_manual", reference_price=100.0,
            candle_timestamp=T0, quote=Quote(bid=99.5, ask=100.5),
        )
        self.assertEqual(len(repo.orders), 1)
        self.assertIsNone(repo.orders[0]["signal_id"])


class PausedSessionTests(unittest.TestCase):
    def open_long(self):
        return [{
            "instrument_id": 1, "quantity": 2.0, "average_entry_price": 100.0,
            "current_price": 100.0, "realized_pnl": 0.0, "entry_fees": 0.0,
        }]

    def test_paused_session_is_marked_to_market_without_trading(self):
        repo = FakeRepository(status="paused", positions=self.open_long())
        repo.session["cash"] = 800
        complete_candle(make_service(repo), open_price=110.0)

        self.assertEqual(repo.orders, [])
        self.assertEqual(repo.claims, {})
        self.assertAlmostEqual(repo.positions[1]["current_price"], 110.0)
        self.assertAlmostEqual(repo.session["unrealized_pnl"], 20.0)
        # Non-spot accounting: equity = cash + unrealised PnL.
        self.assertAlmostEqual(repo.session["equity"], 800 + 20.0)

    def test_paused_session_without_positions_is_left_alone(self):
        repo = FakeRepository(status="paused")
        complete_candle(make_service(repo), open_price=110.0)

        self.assertEqual(repo.orders, [])
        self.assertEqual(repo.portfolio_updates, [])

    def test_stopped_session_is_not_processed(self):
        repo = FakeRepository(status="stopped", positions=self.open_long())
        complete_candle(make_service(repo), open_price=110.0)

        self.assertEqual(repo.orders, [])
        self.assertEqual(repo.portfolio_updates, [])


class LivePriceTests(unittest.TestCase):
    def open_long(self):
        return [{
            "instrument_id": 1, "quantity": 2.0, "average_entry_price": 100.0,
            "current_price": 100.0, "realized_pnl": 0.0, "entry_fees": 0.0,
        }]

    def minute_candle(self, service, instrument_id=1, open_price=105.0):
        closed = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=1)
        service._process_completed_candle(
            {"timeframe": "1m", "timestamp": closed, "instrument_id": instrument_id},
            {"timeframe": "1m", "timestamp": closed + timedelta(minutes=1),
             "instrument_id": instrument_id, "open": open_price},
        )

    def test_open_position_is_revalued_every_minute_without_trading(self):
        repo = FakeRepository(positions=self.open_long())
        repo.session["cash"] = 800
        self.minute_candle(make_service(repo), open_price=105.0)

        self.assertEqual(repo.orders, [])
        self.assertEqual(repo.claims, {})
        self.assertAlmostEqual(repo.positions[1]["current_price"], 105.0)
        self.assertAlmostEqual(repo.session["unrealized_pnl"], 10.0)
        self.assertAlmostEqual(repo.session["equity"], 810.0)
        # No candle of the session itself was processed.
        self.assertIsNone(repo.portfolio_updates[-1]["timestamp"])

    def test_paused_session_is_revalued_too(self):
        repo = FakeRepository(status="paused", positions=self.open_long())
        self.minute_candle(make_service(repo), open_price=95.0)

        self.assertAlmostEqual(repo.positions[1]["current_price"], 95.0)

    def test_session_without_positions_is_left_alone(self):
        repo = FakeRepository()
        self.minute_candle(make_service(repo))

        self.assertEqual(repo.portfolio_updates, [])

    def test_other_instrument_is_ignored(self):
        repo = FakeRepository(positions=self.open_long())
        self.minute_candle(make_service(repo), instrument_id=2)

        self.assertEqual(repo.portfolio_updates, [])

    def test_stopped_session_is_not_revalued(self):
        repo = FakeRepository(status="stopped", positions=self.open_long())
        self.minute_candle(make_service(repo))

        self.assertEqual(repo.portfolio_updates, [])


class RunAgainTests(unittest.TestCase):
    def test_run_again_copies_parameters_and_settings(self):
        repo = FakeRepository(status="stopped")
        make_service(repo).rerun_session(7, user_id=1)

        created = repo.created[0]
        self.assertEqual(created["parent_session_id"], 7)
        self.assertEqual(created["parameters"], {"fast": 20, "slow": 50})
        self.assertEqual(created["settings"], repo.session["settings"])
        self.assertEqual(created["strategy"]["id"], 3)
        self.assertEqual(created["strategy"]["timeframe"], "1h")

    def test_only_stopped_sessions_can_run_again(self):
        repo = FakeRepository(status="running")
        with self.assertRaises(ValueError):
            make_service(repo).rerun_session(7, user_id=1)

    def test_other_users_cannot_run_a_session_again(self):
        repo = FakeRepository(status="stopped")
        with self.assertRaises(ValueError):
            make_service(repo).rerun_session(7, user_id=2)


class FakeSettingsRepository:
    def get_settings(self, user_id):
        return {"initial_capital": 10, "taker_fee": 0.4, "slippage": 0.05,
                "position_sizing": "compounding", "position_allocation": 25}


class SessionSettingsTests(unittest.TestCase):
    def service(self):
        return TradingSessionService(
            repository=FakeRepository(), strategy_repository=FakeSettingsRepository(),
            market_data_repository=object(),
        )

    def test_position_sizing_comes_from_the_strategy(self):
        settings = self.service()._session_settings(
            1, {"position_sizing": "fixed", "position_allocation": 1.0},
        )
        self.assertEqual(settings["positionAllocation"], 1.0)
        self.assertEqual(settings["positionSizing"], "fixed")
        self.assertEqual(settings["initialCapital"], 10.0)
        self.assertEqual(settings["slippage"], 0.05)

    def test_user_settings_are_the_fallback(self):
        settings = self.service()._session_settings(1, {})
        self.assertEqual(settings["positionAllocation"], 0.25)
        self.assertEqual(settings["positionSizing"], "compounding")


class PortfolioSummaryTests(unittest.TestCase):
    def test_stopped_sessions_do_not_count_towards_the_totals(self):
        sessions = [
            {"id": 1, "status": "running", "initial_capital": 1000, "cash": 500, "equity": 1100,
             "realized_pnl": 50, "unrealized_pnl": 50},
            {"id": 2, "status": "paused", "initial_capital": 1000, "cash": 1000, "equity": 990,
             "realized_pnl": -10, "unrealized_pnl": 0},
            {"id": 3, "status": "stopped", "initial_capital": 1000, "cash": 1200, "equity": 1200,
             "realized_pnl": 200, "unrealized_pnl": 0},
        ]
        summary = build_portfolio_summary(sessions, FakeRepository())
        totals = summary["portfolio"]

        self.assertEqual(totals["initial_capital"], 2000)
        self.assertEqual(totals["equity"], 2090)
        self.assertEqual(totals["cash"], 1500)
        self.assertEqual(totals["realized_pnl"], 40)
        self.assertEqual(totals["active_sessions"], 2)
        self.assertEqual(totals["stopped_sessions"], 1)
        self.assertEqual(len(summary["sessions"]), 3)

    def test_usd_and_eur_sessions_are_totalled_separately(self):
        from modules.execution import order_limits
        order_limits.clear_cache()
        rows = lambda: [  # noqa: E731
            {"id": 1, "symbol": "BTC/USD", "base_asset": "BTC", "quote_asset": "USD"},
            {"id": 4, "symbol": "BTC/EUR", "base_asset": "BTC", "quote_asset": "EUR"},
        ]
        sessions = [
            {"id": 1, "status": "running", "instrument_id": 1, "initial_capital": 1000, "cash": 1000, "equity": 1000},
            {"id": 2, "status": "running", "instrument_id": 4, "initial_capital": 500, "cash": 500, "equity": 510},
        ]
        totals = build_portfolio_summary(sessions, FakeRepository(), rows)["portfolio"]
        order_limits.clear_cache()

        self.assertIsNone(totals["currency"])
        by_currency = {group["currency"]: group for group in totals["by_currency"]}
        self.assertEqual(by_currency["USD"]["equity"], 1000)
        self.assertEqual(by_currency["EUR"]["equity"], 510)
        self.assertEqual(by_currency["EUR"]["active_sessions"], 1)


if __name__ == "__main__":
    unittest.main()
