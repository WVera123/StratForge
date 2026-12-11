# Phase 4c of the Automated Trading Proof of Concept: the Risk Manager (11
# checks before every order, research document 6.5.2), the pause rules
# (6.5.3) and the emergency stop (6.5.4). Same fake exchange and in-memory
# database as test_live_orders (testing level 1, 6.6.1).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import unittest
from datetime import datetime, timedelta, timezone

from test_live_kraken import ok
from test_live_orders import BTC, NOW, USER, InMemoryLiveRepository, LiveTestCase, currencies

from modules.execution.models import Quote  # noqa: E402

from modules.live_trading import config  # noqa: E402
from modules.live_trading.live.engine import LiveSessionRefused, LiveTradingService  # noqa: E402
from modules.live_trading.live.risk import RiskMonitor  # noqa: E402


def open_position(repo, quantity=0.002, price=50000.0, session_id=1):
    repo.upsert_position(session_id=session_id, instrument_id=BTC, quantity=quantity, side="long",
                         average_entry_price=price, current_price=price, realized_pnl=0.0,
                         unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.4)


class RiskTestCase(LiveTestCase):
    def setUp(self):
        super().setUp()
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})

    def send_buy(self):
        self.signal("buy")
        self.manager.send_pending()
        return self.order()

    def assert_refused(self, order, check, paused):
        self.assertEqual(order["status"], "not_placed")
        self.assertTrue(order["status_reason"].startswith(f"Risk check {check}:"), order["status_reason"])
        self.assertEqual(self.kraken.calls("AddOrder"), [])
        self.assertEqual(len(self.repo.events("order_rejected_risk")), 1)
        self.assertEqual(self.repo.sessions[1]["status"], "paused" if paused else "running")


class RiskCheckTests(RiskTestCase):
    def test_order_within_all_limits_is_sent(self):
        order = self.send_buy()
        self.assertEqual(order["status"], "open")
        self.assertEqual(len(self.kraken.calls("AddOrder")), 1)

    def test_1_emergency_stop_blocks_every_order(self):
        self.repo.emergency[USER] = 1
        self.assert_refused(self.send_buy(), 1, paused=False)

    def test_2_kraken_engine_not_online_skips_without_pause(self):
        self.kraken.answers["SystemStatus"] = ok({"status": "maintenance"})
        self.assert_refused(self.send_buy(), 2, paused=False)

    def test_3_no_fresh_quote_at_sending(self):
        self.signal("buy")
        self.quote = None
        self.manager.send_pending()
        self.assert_refused(self.order(), 3, paused=False)

    def test_5_order_above_the_maximum_order_amount_pauses(self):
        self.repo.sessions[1]["risk_limits"] = {"maxOrderAmount": 50.0}
        self.assert_refused(self.send_buy(), 5, paused=True)

    def test_6_other_live_sessions_do_not_limit_the_order(self):
        # No maximum per user (6.5.2): only the balance at Kraken (check 11).
        self.repo.exposure = 100000.0
        order = self.send_buy()
        self.assertNotEqual(order["status"], "not_placed", order.get("status_reason"))

    def test_6_position_above_the_session_amount_pauses(self):
        self.signal("buy")
        self.repo.sessions[1].update(initial_capital=10.0, cash=10.0, risk_limits={"maxOrderAmount": 1000.0})
        self.manager.send_pending()
        self.assert_refused(self.order(), 6, paused=True)

    def test_7_too_many_orders_in_an_hour_pauses(self):
        self.repo.sessions[1]["risk_limits"] = {"ordersPerHour": 2}
        for _ in range(2):
            self.repo.create_live_order("tx", session_id=1, instrument_id=BTC, side="buy", quantity=0.001,
                                        signal="buy", reference_price=50000.0, client_order_id="x")
            last = self.repo.orders[len(self.repo.orders)]
            last.update(status="filled", sent_at=self.now - timedelta(minutes=10))
        self.signal("buy")
        self.manager.send_pending()
        self.assert_refused(self.order(3), 7, paused=True)

    def test_8_session_loss_limit_pauses(self):
        self.repo.sessions[1].update(cash=80.0)
        self.assert_refused(self.send_buy(), 8, paused=True)
        self.assertIn("session loss limit", self.repo.sessions[1]["pause_reason"])

    def test_8_daily_loss_limit_pauses(self):
        self.repo.sessions[1].update(cash=94.0, risk_state={"day": "2026-12-10", "dayStartEquity": 100.0})
        self.assert_refused(self.send_buy(), 8, paused=True)
        self.assertIn("daily loss limit", self.repo.sessions[1]["pause_reason"])

    def test_first_check_of_the_day_stores_the_start_equity(self):
        self.send_buy()
        self.assertEqual(self.repo.sessions[1]["risk_state"], {"day": "2026-12-10", "dayStartEquity": 100.0})

    def test_small_price_rise_before_sending_is_not_a_limit_breach(self):
        self.signal("buy")
        self.quote = Quote(bid=50140.0, ask=50150.0, timestamp=NOW)
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "open")

    def test_9_price_moved_away_from_the_signal_candle(self):
        self.signal("buy")
        self.quote = Quote(bid=51500.0, ask=51510.0, timestamp=NOW)
        self.manager.send_pending()
        self.assert_refused(self.order(), 9, paused=False)

    def test_10_spread_too_wide(self):
        self.signal("buy")
        self.quote = Quote(bid=49800.0, ask=50100.0, timestamp=NOW)
        self.manager.send_pending()
        self.assert_refused(self.order(), 10, paused=False)

    def test_11_not_enough_balance_at_kraken_pauses(self):
        self.kraken.answers["BalanceEx"] = ok({"ZUSD": {"balance": "120.0", "hold_trade": "70.0"}})
        self.assert_refused(self.send_buy(), 11, paused=True)

    def test_11_sell_needs_the_coins_at_kraken(self):
        open_position(self.repo)
        self.repo.sessions[1]["cash"] = 0.0
        self.kraken.answers["BalanceEx"] = ok({"XXBT": {"balance": "0.001", "hold_trade": "0"}})
        self.signal("sell")
        self.manager.send_pending()
        self.assert_refused(self.order(), 11, paused=True)

    def test_a_sell_is_never_blocked_by_a_loss_limit(self):
        # Checks 5 to 8 only apply to buys: a limit must not keep a position open.
        open_position(self.repo, price=50000.0)
        self.repo.sessions[1].update(cash=0.0, initial_capital=200.0)
        self.signal("sell")
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "open")


class PauseRuleTests(RiskTestCase):
    def test_key_error_before_sending_pauses_all_sessions_of_the_user(self):
        self.repo.add_session(instrument_id=2)
        self.kraken.answers["BalanceEx"] = {"error": ["EAPI:Invalid key"]}
        order = self.send_buy()
        self.assertEqual(order["status"], "not_placed")
        self.assertEqual([s["status"] for s in self.repo.sessions.values()], ["paused", "paused"])

    def test_rate_limit_makes_the_order_unknown_and_pauses(self):
        self.kraken.answers["AddOrder"] = {"error": ["EAPI:Rate limit exceeded"]}
        self.assertEqual(self.send_buy()["status"], "unknown")
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_unknown_error_code_pauses(self):
        self.kraken.answers["AddOrder"] = {"error": ["EWeird:Something new"]}
        self.assertEqual(self.send_buy()["status"], "unknown")
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_three_kraken_rejections_in_a_row_pause(self):
        self.kraken.answers["AddOrder"] = {"error": ["EOrder:Invalid order"]}
        for _ in range(3):
            self.signal("buy")
            self.manager.send_pending()
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertIn("3 orders in a row", self.repo.sessions[1]["pause_reason"])

    def test_risk_refusals_do_not_count_as_rejections(self):
        self.kraken.answers["SystemStatus"] = ok({"status": "maintenance"})
        for _ in range(3):
            self.signal("buy")
            self.manager.send_pending()
        self.assertEqual(self.repo.sessions[1]["status"], "running")


class EmergencyStopTests(RiskTestCase):
    def setUp(self):
        super().setUp()
        self.service = LiveTradingService(repository=self.repo, strategy_repository=object(),
                                          market_data_repository=object())

    def test_api_side_sets_the_flag_and_stops_all_sessions_at_once(self):
        self.repo.add_session(instrument_id=2, status="paused")
        result = self.service.emergency_stop(USER, 1)
        self.assertEqual(result["sessions"], [1, 2])
        self.assertEqual({s["status"] for s in self.repo.sessions.values()}, {"emergency_stopped"})
        self.assertEqual(len(self.repo.events("emergency_stop")), 2)

    def test_unsent_order_is_dropped_and_open_order_canceled_by_its_own_id(self):
        self.send_buy()
        self.repo.create_live_order(
            "tx", session_id=1, instrument_id=BTC, side="buy", quantity=0.001, signal="buy",
            reference_price=50000.0, client_order_id="pending-1")
        self.kraken.answers["CancelOrder"] = ok({"count": 1})
        self.service.emergency_stop(USER, 1)
        self.manager.progress_emergency()

        self.assertEqual(self.order(2)["status"], "not_placed")
        cancels = self.kraken.calls("CancelOrder")
        self.assertEqual(len(cancels), 1)
        self.assertIn(self.order(1)["client_order_id"], cancels[0].content.decode())
        self.assertEqual(self.kraken.calls("CancelAll"), [])

    def test_level_1_keeps_the_position(self):
        open_position(self.repo)
        self.service.emergency_stop(USER, 1)
        self.manager.progress_emergency()
        self.assertEqual(self.repo.orders, {})

    def test_level_2_sells_the_position_and_that_order_passes_the_checks(self):
        open_position(self.repo)
        self.repo.sessions[1]["cash"] = 0.0
        self.service.emergency_stop(USER, 2)
        self.manager.progress_emergency()
        sell = self.order()
        self.assertEqual((sell["side"], sell["signal"]), ("sell", "exit_emergency"))
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "open")

    def test_new_session_and_resume_are_refused_while_active(self):
        self.repo.sessions[1]["status"] = "paused"
        self.repo.emergency[USER] = 1
        with self.assertRaises(ValueError):
            self.service.resume_session(1, USER)

    def test_clearing_pauses_the_sessions_for_a_manual_resume(self):
        self.service.emergency_stop(USER, 1)
        self.service.clear_emergency(USER)
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertIsNone(self.repo.get_emergency(USER))
        self.assertEqual(len(self.repo.events("emergency_cleared")), 1)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryLiveRepository()
        self.repo.add_session()
        self.quote = Quote(bid=49990.0, ask=50000.0, timestamp=NOW)
        self.paused = []
        self.tick = 0.0
        self.monitor = RiskMonitor(
            self.repo, lambda _i: self.quote, lambda session_id, reason: self.paused.append((session_id, reason)),
            clock=lambda: NOW, monotonic=lambda: self.tick,
        )

    def test_loss_limit_pauses_without_an_order(self):
        open_position(self.repo, quantity=0.002, price=50000.0)
        self.repo.sessions[1].update(cash=0.0, initial_capital=100.0)
        self.quote = Quote(bid=40000.0, ask=40010.0, timestamp=NOW)
        self.monitor.run_once()
        self.assertEqual(len(self.paused), 1)
        self.assertIn("session loss limit", self.paused[0][1])

    def test_missing_market_data_pauses_after_five_minutes(self):
        self.quote = None
        self.monitor.run_once()
        self.tick = config.MARKET_DATA_PAUSE_SECONDS - 1
        self.monitor.run_once()
        self.assertEqual(self.paused, [])
        self.tick = config.MARKET_DATA_PAUSE_SECONDS
        self.monitor.run_once()
        self.assertIn("no market data", self.paused[0][1])


class StartLimitTests(unittest.TestCase):
    def setUp(self):
        from test_live_orders import StartSessionTests

        helper = StartSessionTests("test_session_uses_amount_and_real_fee")
        helper.setUp()
        self.addCleanup(helper.tearDown)
        self.repo, self.service, self.start = helper.repo, helper.service, helper.start

    def test_defaults_follow_the_research_and_the_paper_rates(self):
        self.repo.paper_rates = (2, 5)
        session = self.start(amount=80)
        limits = session["risk_limits"]
        self.assertEqual(limits["maxOrderAmount"], 80.0)
        self.assertEqual((limits["ordersPerHour"], limits["ordersPerDay"]), (6, 15))
        self.assertEqual((limits["dailyLossPct"], limits["sessionLossPct"]), (5.0, 15.0))
        self.assertEqual(session["max_loss"], {"daily": 4.0, "session": 12.0})
        self.assertIn("Limits:", self.repo.events("started")[0][2])

    def test_without_paper_orders_the_default_rates_apply(self):
        limits = self.start()["risk_limits"]
        self.assertEqual((limits["ordersPerHour"], limits["ordersPerDay"]), (30, 200))

    def test_user_can_lower_and_raise_a_limit(self):
        # No system maximum (6.5.2); only a percentage above 100 is invalid.
        self.assertEqual(self.start(risk_limits={"dailyLossPct": 2})["risk_limits"]["dailyLossPct"], 2.0)
        self.repo.sessions.clear()
        limits = self.start(risk_limits={"sessionLossPct": 50, "maxOrderAmount": 5000})["risk_limits"]
        self.assertEqual((limits["sessionLossPct"], limits["maxOrderAmount"]), (50.0, 5000.0))

    def test_invalid_limit_is_refused(self):
        for overrides in ({"sessionLossPct": 150}, {"ordersPerHour": 0}):
            with self.assertRaises(LiveSessionRefused) as raised:
                self.start(risk_limits=overrides)
            self.assertEqual(raised.exception.code, "invalid_limits")

    def test_session_whose_order_is_above_the_order_maximum_is_refused(self):
        with self.assertRaises(LiveSessionRefused) as raised:
            self.start(amount=200, risk_limits={"maxOrderAmount": 100})
        self.assertEqual(raised.exception.code, "order_size_limit")

    def test_no_new_session_during_an_emergency_stop(self):
        self.repo.emergency[USER] = 1
        with self.assertRaises(LiveSessionRefused) as raised:
            self.start()
        self.assertEqual(raised.exception.code, "emergency_stop_active")


class GapTests(unittest.TestCase):
    def test_gap_in_live_candles_pauses_the_session_on_that_market(self):
        repo = InMemoryLiveRepository()
        repo.add_session(timeframe="1m")
        repo.add_session(timeframe="1h")
        service = LiveTradingService(repository=repo, strategy_repository=object(), market_data_repository=object())
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        service._pause_on_gap(
            {"timeframe": "1m", "timestamp": now - timedelta(minutes=4), "instrument_id": BTC},
            {"timeframe": "1m", "timestamp": now, "instrument_id": BTC},
        )
        self.assertEqual(repo.sessions[1]["status"], "paused")
        self.assertIn("gap", repo.sessions[1]["pause_reason"])
        self.assertEqual(repo.sessions[2]["status"], "running")


if __name__ == "__main__":
    unittest.main()
