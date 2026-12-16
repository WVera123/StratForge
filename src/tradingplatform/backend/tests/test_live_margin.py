# Automated Trading for every strategy principle (research document 6.2.2,
# AT-12): a long goes through the spot market, a short through Kraken spot
# margin with leverage 2 and at most the session amount. Same fake exchange
# and in-memory database as test_live_orders (testing level 1, 6.6.1).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import unittest
from datetime import timedelta

from test_live_kraken import ASSET_PAIRS, ok
from test_live_orders import BTC, NOW, QUOTE, USER, InMemoryLiveRepository, LiveTestCase

from modules.execution import order_limits  # noqa: E402
import pandas as pd  # noqa: E402

from modules.execution.backtester import EventDrivenBacktester  # noqa: E402
from modules.execution.costs import cost_summary, margin_cost, margin_fees_of_trades, rollover_periods  # noqa: E402
from modules.execution.models import CostModel, Fill, Quote  # noqa: E402
from modules.execution.order_limits import OrderLimits  # noqa: E402
from modules.execution.portfolio import Portfolio  # noqa: E402

from modules.live_trading import config  # noqa: E402
from modules.live_trading.kraken.pairs import PairCatalog  # noqa: E402
from modules.live_trading.live.engine import LiveSessionRefused, LiveTradingService  # noqa: E402
from modules.live_trading.live.execution import margin_flags  # noqa: E402
from modules.live_trading.live.reconciliation import ReconciliationService, short_volume  # noqa: E402
from modules.live_trading.live.risk import session_equity  # noqa: E402

ETH = 2
ETH_QUOTE = Quote(bid=2999.0, ask=3000.0, timestamp=NOW)
SYMBOLS = {BTC: "BTC/USD", ETH: "ETH/USD"}
# Kraken's margin fees for BTC in the table of order_limits: 0.02% at the
# opening and 0.02% per 4 hours.
BTC_MARGIN_RATE = 0.0002


def currencies():
    return [{"id": instrument_id, "symbol": symbol} for instrument_id, symbol in SYMBOLS.items()]


class MarginRepository(InMemoryLiveRepository):
    def instrument_symbol(self, instrument_id):
        return SYMBOLS[int(instrument_id)]

    def position(self, instrument_id=BTC, session_id=1):
        return self.positions.get((session_id, instrument_id), {})


def short_position(repo, quantity=-0.002, price=50000.0, instrument_id=BTC, session_id=1):
    repo.upsert_position(session_id=session_id, instrument_id=instrument_id, quantity=quantity, side="short",
                         average_entry_price=price, current_price=price, realized_pnl=0.0,
                         unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.4)


class MarginTestCase(LiveTestCase):
    principle = "mean_reversion"

    def setUp(self):
        super().setUp()
        order_limits.clear_cache()
        self.repo = MarginRepository()
        self.session = self.repo.add_session(principle=self.principle)
        self.execution.repository = self.repo
        self.execution.currencies_fn = currencies
        self.processor.repository = self.repo
        self.manager.repository = self.repo
        self.manager.risk.repository = self.repo
        self.quotes = {BTC: QUOTE, ETH: ETH_QUOTE}
        self.manager.quote_fn = lambda instrument_id: self.quotes.get(int(instrument_id))
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})

    def tearDown(self):
        order_limits.clear_cache()
        super().tearDown()

    def fill(self, order, exec_id="TX-1", price="49990.0", fee="0.4", timestamp="2026-12-10T12:00:02.000Z"):
        return self.processor.handle_execution(USER, self.execution_event(
            order, qty=str(order["quantity"]), price=price, fee=fee, exec_id=exec_id, timestamp=timestamp,
        ))


class MarginFlagTests(unittest.TestCase):
    def test_long_positions_stay_on_the_spot_market(self):
        self.assertEqual(margin_flags("buy", 0.0, spot=False), (None, False))
        self.assertEqual(margin_flags("sell", 0.002, spot=False), (None, False))

    def test_a_short_opens_with_leverage_and_closes_with_reduce_only(self):
        self.assertEqual(margin_flags("sell", 0.0, spot=False), (config.MARGIN_LEVERAGE, False))
        self.assertEqual(margin_flags("sell", -0.001, spot=False), (config.MARGIN_LEVERAGE, False))
        self.assertEqual(margin_flags("buy", -0.002, spot=False), (config.MARGIN_LEVERAGE, True))

    def test_rule_based_never_uses_margin(self):
        self.assertEqual(margin_flags("sell", 0.0, spot=True), (None, False))
        self.assertEqual(margin_flags("buy", -0.002, spot=True), (None, False))

    def test_leverage_two_reaches_the_margin_call_at_a_sixty_percent_rise(self):
        # Margin level starts at 200% and Kraken calls at 80%, liquidates at 40% (6.2.2).
        self.assertEqual(config.price_rise_to_level(config.MARGIN_CALL_LEVEL_PCT), 60.0)
        self.assertEqual(config.price_rise_to_level(config.LIQUIDATION_LEVEL_PCT), 80.0)


class MarginCostTests(unittest.TestCase):
    def costs(self, rate=0.001):
        return CostModel().with_order_limits({1: OrderLimits(margin_open_rate=rate, margin_rollover_rate=rate)})

    def open_and_close(self, is_spot=False, target=-1, hours=9):
        portfolio = Portfolio(1000.0, is_spot=is_spot)
        costs = self.costs()
        portfolio.rebalance(instrument_id=1, target=target, reference_price=100.0, timestamp=NOW, signal="short",
                            costs=costs, allocation_fraction=0.1)
        fills, trades = portfolio.rebalance(instrument_id=1, target=0, reference_price=100.0,
                                            timestamp=NOW + timedelta(hours=hours), signal="exit",
                                            costs=costs, allocation_fraction=0.1)
        return portfolio, fills, trades

    def test_rollover_counts_whole_periods_of_four_hours(self):
        self.assertEqual(rollover_periods(NOW, NOW + timedelta(hours=3, minutes=59)), 0)
        self.assertEqual(rollover_periods(NOW, NOW + timedelta(hours=9)), 2)
        self.assertAlmostEqual(margin_cost(100.0, NOW, NOW + timedelta(hours=9), 0.001, 0.001), 0.3)

    def test_closing_a_short_pays_the_opening_and_rollover_fees(self):
        # A short of 100 open for 9 hours: 0.1% at opening plus 2 x 0.1% rollover.
        portfolio, fills, trades = self.open_and_close()
        self.assertAlmostEqual(fills[0].extra["margin_fee"], 0.3)
        self.assertAlmostEqual(fills[0].fee, 0.3)
        self.assertAlmostEqual(trades[0]["fees"], 0.3)
        self.assertAlmostEqual(portfolio.cash, 1000.0 - 0.3)
        self.assertAlmostEqual(portfolio.realized_pnl, -0.3)

    def test_long_positions_pay_no_margin_fees(self):
        portfolio, fills, _ = self.open_and_close(target=1)
        self.assertNotIn("margin_fee", fills[0].extra)
        self.assertAlmostEqual(portfolio.cash, 1000.0)

    def test_open_short_counts_its_margin_fees_in_unrealised_pnl(self):
        # A short of 100 open for 9 hours has built up 0.1% opening fee plus
        # 2 x 0.1% rollover: unrealised P/L and equity show it before closing.
        portfolio = Portfolio(1000.0, is_spot=False)
        portfolio.rebalance(instrument_id=1, target=-1, reference_price=100.0, timestamp=NOW, signal="short",
                            costs=self.costs(), allocation_fraction=0.1)
        snapshot = portfolio.mark({1: 100.0}, NOW + timedelta(hours=9))
        self.assertAlmostEqual(snapshot["accrued_margin_fees"], 0.3)
        self.assertAlmostEqual(snapshot["unrealized_pnl"], -0.3)
        self.assertAlmostEqual(snapshot["equity"], 1000.0 - 0.3)

    def test_equity_does_not_jump_when_the_short_closes(self):
        portfolio = Portfolio(1000.0, is_spot=False)
        costs = self.costs()
        portfolio.rebalance(instrument_id=1, target=-1, reference_price=100.0, timestamp=NOW, signal="short",
                            costs=costs, allocation_fraction=0.1)
        before = portfolio.mark({1: 100.0}, NOW + timedelta(hours=9))["equity"]
        portfolio.rebalance(instrument_id=1, target=0, reference_price=100.0,
                            timestamp=NOW + timedelta(hours=9), signal="exit", costs=costs, allocation_fraction=0.1)
        after = portfolio.mark({1: 100.0}, NOW + timedelta(hours=9))["equity"]
        self.assertAlmostEqual(before, after)

    def test_reloaded_short_keeps_counting_margin_fees(self):
        # Paper and live sessions reload the portfolio from the database at
        # every candle; the rates come from the pair's order limits.
        from modules.trading.services.session_state import load_portfolio
        rows = [{"instrument_id": 1, "quantity": -1.0, "average_entry_price": 100.0, "entry_fees": 0.0,
                 "entry_timestamp": NOW, "realized_pnl": 0.0, "current_price": 100.0}]
        session = {"initial_capital": 1000.0, "cash": 1000.0, "realized_pnl": 0.0, "principle": "mean_reversion"}
        portfolio = load_portfolio(session, rows, {1: (0.001, 0.001)})
        snapshot = portfolio.mark({1: 100.0}, NOW + timedelta(hours=9))
        self.assertAlmostEqual(snapshot["unrealized_pnl"], -0.3)
        self.assertAlmostEqual(portfolio.position_net_unrealized(portfolio.position(1)), -0.3)

    def test_rule_based_sessions_accrue_no_margin_fees(self):
        portfolio = Portfolio(1000.0, is_spot=True)
        portfolio.rebalance(instrument_id=1, target=1, reference_price=100.0, timestamp=NOW, signal="buy",
                            costs=self.costs(), allocation_fraction=0.1)
        self.assertEqual(portfolio.mark({1: 100.0}, NOW + timedelta(hours=9))["accrued_margin_fees"], 0.0)

    def backtest(self, principle, signals):
        # Hourly candles; a signal fills at the next candle's open.
        frame = pd.DataFrame({
            "timestamp": [NOW + timedelta(hours=i) for i in range(len(signals))],
            "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1.0, "signal": signals,
        })
        return EventDrivenBacktester(principle, self.costs(), initial_capital=1000.0, allocation=0.1).run(frame)

    def test_backtest_short_pays_the_margin_fees(self):
        # Short filled at hour 1, closed at hour 10: 9 hours, 2 rollover periods.
        run = self.backtest("mean_reversion", ["short"] + ["hold"] * 8 + ["exit_mean", "hold"])
        margin = sum(fill.extra.get("margin_fee", 0.0) for fill in run.fills)
        self.assertAlmostEqual(margin, 0.3)
        self.assertAlmostEqual(run.total_fees, 0.3)
        self.assertAlmostEqual(run.equity_curve[-1]["equity"], 1000.0 - 0.3)

    def test_backtest_long_pays_no_margin_fees(self):
        run = self.backtest("mean_reversion", ["long"] + ["hold"] * 8 + ["exit_mean", "hold"])
        self.assertAlmostEqual(run.total_fees, 0.0)

    def test_closed_short_trades_give_the_same_margin_fees(self):
        # Paper and live analytics recompute them from the closed trades.
        trades = [
            {"side": "short", "instrument_id": 1, "entry_price": 100.0, "quantity": 1.0,
             "entry_timestamp": NOW, "exit_timestamp": NOW + timedelta(hours=9)},
            {"side": "long", "instrument_id": 1, "entry_price": 100.0, "quantity": 1.0,
             "entry_timestamp": NOW, "exit_timestamp": NOW + timedelta(hours=9)},
        ]
        limits = OrderLimits(margin_open_rate=0.001, margin_rollover_rate=0.001)
        self.assertAlmostEqual(margin_fees_of_trades(trades, lambda _: limits), 0.3)

    def test_cost_summary_shows_the_margin_part_of_the_fees(self):
        summary = cost_summary(net_result=-1.0, fees=1.0, slippage=0.0, spread=0.0, closed_trades=[],
                               initial_capital=100.0, start=None, end=None, taker_fee_rate=0.0,
                               slippage_rate=0.0, margin_fees=0.3)
        self.assertEqual((summary["fees"], summary["margin_fees"]), (1.0, 0.3))

    def test_kraken_pairs_carry_the_margin_fees(self):
        limits = order_limits.limits_for_symbol("BTC/EUR")
        self.assertEqual((limits.margin_open_rate, limits.margin_rollover_rate), (0.0002, 0.0002))
        self.assertEqual(order_limits.limits_for_symbol("SOL/USD").margin_rollover_rate, 0.0004)


class ShortOrderTests(MarginTestCase):
    def test_short_signal_stores_a_margin_sell(self):
        self.signal("short")
        order = self.order()
        self.assertEqual((order["side"], order["leverage"], order["reduce_only"]), ("sell", 2, False))
        self.assertLessEqual(order["quantity"] * QUOTE.bid, 100.0)
        self.assertIn("margin (opens a short)", self.repo.events("order_sent")[0][2])

    def test_long_signal_of_mean_reversion_is_a_spot_buy(self):
        self.signal("long")
        self.assertEqual((self.order()["side"], self.order()["leverage"]), ("buy", None))

    def test_short_is_sent_with_leverage_and_booked_as_a_negative_position(self):
        self.signal("short")
        self.manager.send_pending()
        params = self.add_order_params()
        self.assertEqual((params["type"], params["leverage"]), ("sell", "2"))
        self.assertNotIn("reduce_only", params)
        self.assertEqual(len(self.kraken.calls("TradeBalance")), 1)

        self.fill(self.order())
        self.assertAlmostEqual(self.repo.position()["quantity"], -self.order()["quantity"])
        self.assertEqual(self.repo.position()["side"], "short")

    def test_exit_closes_the_short_with_reduce_only_and_books_the_margin_fees(self):
        self.signal("short")
        self.manager.send_pending()
        self.fill(self.order())
        quantity = self.order()["quantity"]

        self.signal("exit_mean")
        close = self.order(2)
        self.assertEqual((close["side"], close["leverage"], close["reduce_only"]), ("buy", 2, True))
        self.assertAlmostEqual(close["quantity"], quantity)
        self.manager.send_pending()
        params = self.add_order_params(1)
        self.assertEqual((params["type"], params["leverage"], params["reduce_only"]), ("buy", "2", "true"))

        # Closed 9 hours later: opening fee plus 2 rollover periods (6.2.2).
        self.fill(close, exec_id="TX-2", price="50000.0", timestamp="2026-12-10T21:00:02.000Z")
        self.assertEqual(self.repo.position()["quantity"], 0.0)
        expected = quantity * 49990.0 * BTC_MARGIN_RATE * 3
        self.assertEqual(len(self.repo.events("margin_fee")), 1)
        trade = self.repo.trades[-1]
        self.assertEqual(trade["side"], "short")
        self.assertAlmostEqual(trade["fees"], 0.8 + expected, places=6)

    def test_partial_short_is_topped_up_at_the_next_candle(self):
        self.signal("short")
        self.manager.send_pending()
        order = self.order()
        half = round(order["quantity"] / 2, 8)
        self.processor.handle_execution(USER, self.execution_event(
            order, exec_type="trade", qty=str(half), price="49990.0", order_status_value="canceled",
        ))
        self.assertEqual(self.order()["status"], "canceled")

        self.signal("short")
        top_up = self.order(2)
        self.assertEqual((top_up["side"], top_up["leverage"]), ("sell", 2))
        self.assertAlmostEqual(top_up["quantity"], order["quantity"] - half)


class ShortRiskTests(MarginTestCase):
    def test_short_needs_free_margin(self):
        self.kraken.answers["TradeBalance"] = ok({"mf": "10.0", "e": "10.0"})
        self.signal("short")
        self.manager.send_pending()
        order = self.order()
        self.assertEqual(order["status"], "not_placed")
        self.assertTrue(order["status_reason"].startswith("Risk check 11:"), order["status_reason"])
        self.assertIn("free margin", order["status_reason"])
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_pair_without_margin_refuses_a_short(self):
        pairs = {key: {**value, "leverage_sell": []} for key, value in ASSET_PAIRS.items()}
        self.kraken.answers["AssetPairs"] = ok(pairs)
        self.manager.catalog = PairCatalog(self.pool.public_client())
        self.signal("short")
        self.manager.send_pending()
        self.assertIn("allows no short", self.order()["status_reason"])
        self.assertEqual(self.kraken.calls("AddOrder"), [])

    def test_short_above_the_session_amount_pauses(self):
        self.signal("short")
        self.repo.sessions[1].update(initial_capital=10.0, cash=10.0, risk_limits={"maxOrderAmount": 1000.0})
        self.manager.send_pending()
        self.assertTrue(self.order()["status_reason"].startswith("Risk check 6:"))

    def test_closing_a_short_is_never_blocked_by_a_limit_or_the_balance(self):
        short_position(self.repo)
        self.repo.sessions[1]["risk_limits"] = {"maxOrderAmount": 1.0}
        self.kraken.answers["BalanceEx"] = ok({"ZUSD": {"balance": "0", "hold_trade": "0"}})
        self.signal("exit_mean")
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "open", self.order().get("status_reason"))

    def test_equity_of_a_short_falls_when_the_price_rises(self):
        short_position(self.repo)
        session = self.repo.get_session(1)
        quote = Quote(bid=50990.0, ask=51000.0, timestamp=NOW)
        # Bought back at the ask: 0.002 x (51000 - 50000) = 2 lost.
        self.assertAlmostEqual(session_equity(session, self.repo.get_positions(1), quote), 98.0)


class ShortExitTests(MarginTestCase):
    def test_stop_buys_back_the_short(self):
        short_position(self.repo)
        self.repo.sessions[1]["status"] = "stopping"
        self.manager.progress_stopping()
        close = self.order()
        self.assertEqual((close["side"], close["leverage"], close["reduce_only"]), ("buy", 2, True))
        self.assertAlmostEqual(close["quantity"], 0.002)
        self.assertEqual(close["reference_price"], QUOTE.ask)

    def test_emergency_stop_level_two_buys_back_the_short(self):
        short_position(self.repo)
        self.repo.emergency[USER] = 2
        self.repo.sessions[1]["status"] = "emergency_stopped"
        self.manager.progress_emergency()
        close = self.order()
        self.assertEqual((close["side"], close["reduce_only"], close["signal"]), ("buy", True, "exit_emergency"))
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "open", self.order().get("status_reason"))


class PairsTradingTests(MarginTestCase):
    principle = "pairs_trading"

    def setUp(self):
        super().setUp()
        self.repo.sessions[1]["instrument2_id"] = ETH

    def pair_signal(self, signal="long"):
        return self.execution.execute_pair_signal(
            self.repo.get_session(1), signal=signal, instrument1=BTC, instrument2=ETH, price1=50000.0,
            price2=3000.0, hedge_ratio=1.0, candle_timestamp=NOW, quote1=self.quotes[BTC],
            quote2=self.quotes[ETH], signal_id=11, require_running=True,
        )

    def test_long_spread_is_a_spot_buy_and_a_margin_sell(self):
        self.pair_signal("long")
        buy, sell = self.order(1), self.order(2)
        self.assertEqual((buy["instrument_id"], buy["side"], buy["leverage"]), (BTC, "buy", None))
        self.assertEqual((sell["instrument_id"], sell["side"], sell["leverage"]), (ETH, "sell", 2))

    def test_both_legs_are_sent_at_the_same_candle(self):
        self.pair_signal("long")
        self.manager.send_pending()
        self.assertEqual([self.order(1)["status"], self.order(2)["status"]], ["open", "open"])
        sides = [(params["pair"], params["type"], params.get("leverage"))
                 for params in (self.add_order_params(0), self.add_order_params(1))]
        self.assertEqual(sides, [("XBTUSD", "buy", None), ("ETHUSD", "sell", "2")])

    def test_missing_quote_of_one_leg_skips_the_candle(self):
        self.quotes[ETH] = None
        self.pair_signal("long")
        self.assertEqual(self.repo.orders, {})
        self.assertEqual(len(self.repo.events("candle_skipped")), 1)

    def test_exit_closes_both_legs(self):
        self.repo.upsert_position(session_id=1, instrument_id=BTC, quantity=0.001, side="long",
                                  average_entry_price=50000.0, current_price=50000.0, realized_pnl=0.0,
                                  unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.2)
        short_position(self.repo, quantity=-0.0166, price=3000.0, instrument_id=ETH)
        self.pair_signal("exit_mean")
        sell, buy = self.order(1), self.order(2)
        self.assertEqual((sell["side"], sell["leverage"]), ("sell", None))
        self.assertEqual((buy["side"], buy["leverage"], buy["reduce_only"]), ("buy", 2, True))


class ShortReconciliationTests(MarginTestCase):
    def setUp(self):
        super().setUp()
        self.recon = ReconciliationService(
            self.repo, self.pool, PairCatalog(self.pool.public_client()), self.processor, self.manager._lookup,
            clock=lambda: self.now, monotonic=lambda: 0.0,
        )

    def open_positions(self, volume, closed="0"):
        self.kraken.answers["OpenPositions"] = ok({
            "TPOS-1": {"pair": "XXBTZUSD", "type": "sell", "vol": volume, "vol_closed": closed, "posstatus": "open"},
        })

    def test_short_covered_by_kraken_is_clean(self):
        short_position(self.repo)
        self.open_positions("0.003")
        self.assertEqual(self.recon.reconcile(USER, "periodic")["status"], "ok")

    def test_smaller_short_at_kraken_is_taken_over_and_pauses(self):
        short_position(self.repo)
        self.open_positions("0.002", closed="0.0015")
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual(run["differences"][0]["kind"], "short_shortfall")
        self.assertAlmostEqual(self.repo.position()["quantity"], -0.0005)
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_short_volume_ignores_longs_and_other_pairs(self):
        pair = PairCatalog(self.pool.public_client()).get("BTC/USD")
        positions = {
            "A": {"pair": "XXBTZUSD", "type": "sell", "vol": "0.002", "vol_closed": "0"},
            "B": {"pair": "XXBTZUSD", "type": "buy", "vol": "1", "vol_closed": "0"},
            "C": {"pair": "XETHZUSD", "type": "sell", "vol": "1", "vol_closed": "0"},
        }
        self.assertAlmostEqual(short_volume(positions, pair), 0.002)


class StartMarginSessionTests(unittest.TestCase):
    def setUp(self):
        order_limits.clear_cache()
        self.repo = MarginRepository()
        self.strategy = {"id": 3, "user_id": USER, "principle": "mean_reversion", "crypto1": BTC,
                         "crypto2": None, "timeframe": "1h", "parameters": {}}

        test = self

        class Strategies:
            def get_strategy_by_id(inner, strategy_id):
                return dict(test.strategy)

            def get_settings(inner, user_id):
                return {"initialCapital": 1000, "takerFee": 0.8}

        class MarketData:
            def get_currencies(inner):
                return currencies()

        self.service = LiveTradingService(
            repository=self.repo, strategy_repository=Strategies(), market_data_repository=MarketData(),
        )
        self.service._check_minimum_order = lambda *args: None
        from strategies.strategy_factory import StrategyFactory
        self._validate = StrategyFactory.validate_parameters
        StrategyFactory.validate_parameters = staticmethod(lambda principle, params: params)

    def tearDown(self):
        from strategies.strategy_factory import StrategyFactory
        StrategyFactory.validate_parameters = self._validate
        order_limits.clear_cache()

    def start(self, **overrides):
        args = {"user_id": USER, "strategy_id": 3, "amount": 100, "taker_fee_pct": 0.4,
                "confirm_real_money": True, "acknowledge_few_paper_trades": False, "confirm_margin": True}
        args.update(overrides)
        return self.service.create_live_session(**args)

    def refused_code(self, **overrides):
        with self.assertRaises(LiveSessionRefused) as raised:
            self.start(**overrides)
        return raised.exception.code

    def test_every_principle_can_start(self):
        for principle in ("mean_reversion", "trend_following"):
            self.repo = MarginRepository()
            self.service.repository = self.repo
            self.strategy["principle"] = principle
            session = self.start()
            self.assertTrue(session["settings"]["margin"])
            self.assertEqual(session["settings"]["marginLeverage"], 2)

    def test_a_strategy_that_goes_short_needs_the_margin_confirmation(self):
        self.assertEqual(self.refused_code(confirm_margin=False), "margin_confirmation_required")

    def test_rule_based_needs_no_margin_confirmation(self):
        self.strategy.update(principle="rule_based")
        session = self.start(confirm_margin=False)
        self.assertFalse(session["settings"]["margin"])
        self.assertNotIn("spot margin", self.repo.events("started")[0][2])

    def test_long_only_needs_no_margin_confirmation(self):
        for principle in ("mean_reversion", "trend_following"):
            self.repo = MarginRepository()
            self.service.repository = self.repo
            self.strategy.update(principle=principle, parameters={"trade_direction": "long"})
            session = self.start(confirm_margin=False)
            self.assertFalse(session["settings"]["margin"])
            self.assertIsNone(session["settings"]["marginLeverage"])

    def test_short_only_needs_the_margin_confirmation(self):
        self.strategy.update(parameters={"trade_direction": "short"})
        self.assertEqual(self.refused_code(confirm_margin=False), "margin_confirmation_required")

    def test_preview_of_long_only_uses_no_margin(self):
        self.strategy.update(parameters={"trade_direction": "long"})
        self.assertFalse(self.service.start_preview(USER, 3, 100, 0.4)["margin"]["used"])

    def test_session_without_margin_never_sends_a_margin_order(self):
        from modules.trading.services.session_state import margin_allowed
        self.assertFalse(margin_allowed({"principle": "mean_reversion", "settings": {"margin": False}}))
        self.assertTrue(margin_allowed({"principle": "mean_reversion", "settings": {"margin": True}}))
        self.assertTrue(margin_allowed({"principle": "trend_following", "settings": {}}))
        self.assertFalse(margin_allowed({"principle": "rule_based", "settings": {}}))

    def test_mandate_records_the_margin_confirmation(self):
        self.start()
        self.assertIn("spot margin with leverage 2", self.repo.events("started")[0][2])

    def test_pairs_trading_starts_on_two_pairs(self):
        self.strategy.update(principle="pairs_trading", crypto2=ETH)
        self.assertEqual(self.start()["settings"]["margin"], True)

    def test_pairs_trading_without_second_pair_is_refused(self):
        self.strategy.update(principle="pairs_trading", crypto2=None)
        self.assertEqual(self.refused_code(), "unsupported")

    def test_second_leg_in_use_is_refused(self):
        self.repo.add_session(instrument_id=ETH)
        self.strategy.update(principle="pairs_trading", crypto2=ETH)
        self.assertEqual(self.refused_code(), "pair_in_use")

    def test_single_pair_in_use_as_second_leg_is_refused(self):
        self.repo.add_session(instrument_id=ETH, instrument2_id=BTC)
        self.assertEqual(self.refused_code(), "pair_in_use")

    def test_preview_shows_the_margin_costs_and_levels(self):
        self.strategy.update(principle="pairs_trading", crypto2=ETH)
        preview = self.service.start_preview(USER, 3, 100, 0.4)
        margin = preview["margin"]
        self.assertTrue(margin["used"])
        self.assertEqual([fee["symbol"] for fee in margin["fees"]], ["BTC/USD", "ETH/USD"])
        self.assertEqual(margin["fees"][0]["opening_fee_pct"], 0.02)
        self.assertEqual(margin["fees"][1]["rollover_fee_pct_per_4h"], 0.04)
        self.assertEqual((margin["margin_call_price_rise_pct"], margin["liquidation_price_rise_pct"]), (60.0, 80.0))

    def test_preview_of_rule_based_uses_no_margin(self):
        self.strategy.update(principle="rule_based")
        self.assertEqual(self.service.start_preview(USER, 3, 100, 0.4)["margin"], {"used": False})


class LegacyFillTests(unittest.TestCase):
    def test_fill_without_margin_rates_charges_nothing_extra(self):
        portfolio = Portfolio(100.0)
        portfolio.apply_fill(Fill(instrument_id=1, side="sell", quantity=1.0, price=10.0, reference_price=10.0,
                                  fee=0.0, timestamp=NOW, signal="short"))
        fill = Fill(instrument_id=1, side="buy", quantity=1.0, price=10.0, reference_price=10.0, fee=0.0,
                    timestamp=NOW + timedelta(days=1), signal="exit")
        portfolio.apply_fill(fill)
        self.assertEqual(fill.fee, 0.0)


if __name__ == "__main__":
    unittest.main()
