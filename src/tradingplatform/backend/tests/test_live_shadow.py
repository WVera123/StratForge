# Shadow session in Paper Trading next to every live session (research
# document 6.6.2, AT-14): starting it, following the live session's status,
# and the comparison per order and over the whole session.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import unittest
from datetime import timedelta

from test_live_orders import NOW, USER, InMemoryLiveRepository, StartSessionTests  # noqa: F401

from modules.live_trading.live.risk import RISK_REASON_PREFIX  # noqa: E402
from modules.live_trading.live.shadow import compare_sessions, describe, slippage_advice  # noqa: E402

CANDLE = NOW
NEXT = NOW + timedelta(minutes=1)


def live_order(order_id, side="buy", candle=CANDLE, status="filled", fill_price=100.5, quantity=1.0,
               fee=0.4, reference_price=100.0, bid=99.9, ask=100.1, sent_seconds=2, **extra):
    return {
        "id": order_id, "instrument_id": 1, "candle_timestamp": candle, "side": side, "status": status,
        "fill_price": fill_price if status == "filled" else None, "quantity": quantity,
        "filled_quantity": quantity if status == "filled" else 0.0, "fee": fee if status == "filled" else 0.0,
        "reference_price": reference_price, "bid": bid, "ask": ask,
        "sent_at": candle + timedelta(seconds=sent_seconds), "status_reason": None, **extra,
    }


def shadow_order(order_id, side="buy", candle=CANDLE, fill_price=100.0, quantity=1.0, fee=0.8):
    return {"id": order_id, "instrument_id": 1, "candle_timestamp": candle, "side": side,
            "fill_price": fill_price, "quantity": quantity, "fee": fee, "status": "filled"}


class CompareOrderTests(unittest.TestCase):
    def compare(self, live, shadow, fills=()):
        return compare_sessions(live, shadow, list(fills), [], [], 100.0)

    def test_buy_paid_more_than_the_shadow_is_a_positive_deviation(self):
        row = self.compare([live_order(1)], [shadow_order(11)])["orders"][0]
        self.assertEqual(row["shadow_order_id"], 11)
        self.assertEqual(row["price_deviation_bps"], 50.0)
        self.assertEqual(row["implementation_shortfall_bps"], 50.0)
        # Paid 100.5 against an ask of 100.1 when sent.
        self.assertAlmostEqual(row["slippage_bps"], 39.96, places=2)

    def test_sell_received_less_than_the_shadow_is_a_positive_deviation(self):
        row = self.compare(
            [live_order(1, side="sell", fill_price=99.5)], [shadow_order(11, side="sell", fill_price=100.0)],
        )["orders"][0]
        self.assertEqual(row["price_deviation_bps"], 50.0)
        # Slippage on a sell is against the bid.
        self.assertAlmostEqual(row["slippage_bps"], 40.04, places=2)

    def test_fee_rates_and_volume(self):
        row = self.compare([live_order(1, quantity=0.5, fill_price=100.0, fee=0.2)],
                           [shadow_order(11, quantity=1.0, fee=0.8)])["orders"][0]
        self.assertEqual(row["live_fee_rate_pct"], 0.4)
        self.assertEqual(row["shadow_fee_rate_pct"], 0.8)
        self.assertEqual(row["volume_deviation_pct"], -50.0)

    def test_latency_from_candle_close_to_send_and_first_fill(self):
        fills = [{"order_id": 1, "executed_at": CANDLE + timedelta(seconds=3.5)},
                 {"order_id": 1, "executed_at": CANDLE + timedelta(seconds=2.75)}]
        row = self.compare([live_order(1, sent_seconds=2)], [shadow_order(11)], fills)["orders"][0]
        self.assertEqual(row["latency_to_send_s"], 2.0)
        self.assertEqual(row["latency_to_fill_s"], 0.75)

    def test_orders_are_paired_per_candle_and_side(self):
        result = self.compare(
            [live_order(1, candle=CANDLE), live_order(2, side="sell", candle=NEXT, fill_price=101.0)],
            [shadow_order(12, side="sell", candle=NEXT, fill_price=101.0), shadow_order(11, candle=CANDLE)],
        )
        self.assertEqual([r["shadow_order_id"] for r in result["orders"]], [11, 12])
        self.assertEqual(result["summary"]["matched_orders"], 2)


class MissingOrderTests(unittest.TestCase):
    def test_missing_orders_are_split_by_cause(self):
        live = [
            live_order(1, status="rejected"),
            live_order(2, side="sell", candle=NEXT, status="not_placed",
                       status_reason=f"{RISK_REASON_PREFIX} 7: 30 orders in the last hour"),
        ]
        shadow = [shadow_order(11), shadow_order(12, side="sell", candle=NEXT),
                  shadow_order(13, candle=NEXT + timedelta(minutes=1))]
        result = compare_sessions(live, shadow, [], [], [], 100.0)
        self.assertEqual(result["summary"]["missing_orders"], {
            "total": 3, "not_executed": 2, "refused_by_risk_manager": 1, "no_live_order": 1,
        })
        self.assertEqual([o["shadow_order_id"] for o in result["unmatched_shadow_orders"]], [13])
        # Orders that were not executed have no price to compare.
        self.assertEqual(result["summary"]["price_deviation_bps"]["count"], 0)

    def test_live_order_without_shadow_order(self):
        # E.g. the top-up of a partial fill at the next candle (6.4.2).
        result = compare_sessions([live_order(1)], [], [], [], [], 100.0)
        self.assertEqual(result["summary"]["live_only_orders"], 1)
        self.assertIsNone(result["orders"][0]["price_deviation_bps"])


class SummaryTests(unittest.TestCase):
    def test_describe_gives_mean_median_and_percentiles(self):
        stats = describe([10, 20, 30, 40, None, 50])
        self.assertEqual(stats, {"count": 5, "mean": 30.0, "median": 30.0, "p75": 40.0, "p90": 46.0})

    def test_describe_without_values(self):
        self.assertEqual(describe([None])["count"], 0)

    def test_equity_difference_in_percent_of_the_start_capital(self):
        live_curve = [{"timestamp": "t1", "equity": 100.0}, {"timestamp": "t2", "equity": 98.0}]
        shadow_curve = [{"timestamp": "t1", "equity": 100.0}, {"timestamp": "t2", "equity": 99.5}]
        difference = compare_sessions([], [], [], live_curve, shadow_curve, 100.0)["equity_difference"]
        self.assertEqual(difference["current_pct"], -1.5)
        self.assertEqual([p["difference_pct"] for p in difference["series"]], [0.0, -1.5])

    def test_slippage_advice_only_with_enough_orders_above_the_setting(self):
        summary = {"slippage_bps": describe([12, 15, 20, 25, 30])}
        self.assertIsNone(slippage_advice(summary, 0.2))
        advice = slippage_advice(summary, 0.1)
        self.assertEqual(advice["measured_median_pct"], 0.2)
        self.assertIsNone(slippage_advice({"slippage_bps": describe([50, 60])}, 0.1))


class FakeShadowService:
    def __init__(self, repo):
        self.repo = repo
        self.stopped = []
        self.fail = False
        self.orders = []
        self.curve = []

        service = self

        class Analytics:
            def build(inner, session):
                return {"equity_curve": service.curve, "performance": {"total_net_profit": 1.0}}

        class Repository:
            def list_orders(inner, session_id, limit=200):
                return list(service.orders)

        self.analytics = Analytics()
        self.repository = Repository()

    def stop_session(self, session_id, user_id):
        if self.fail:
            raise ValueError("Cannot stop this session because the latest market price is unavailable.")
        self.stopped.append(session_id)
        for shadow in self.repo.shadows.values():
            if shadow["id"] == session_id:
                shadow["status"] = "stopped"


class ShadowLifecycleTests(unittest.TestCase):
    def setUp(self):
        StartSessionTests.setUp(self)
        self.shadow_service = FakeShadowService(self.repo)
        self.service._shadow_service = self.shadow_service
        self.session = StartSessionTests.start(self)
        self.live_id = int(self.session["id"])

    def tearDown(self):
        StartSessionTests.tearDown(self)

    def shadow(self):
        return self.repo.get_shadow_session(self.live_id)

    def test_shadow_starts_with_the_same_settings_and_capital(self):
        shadow = self.shadow()
        self.assertEqual(self.session["shadow_session_id"], shadow["id"])
        self.assertEqual(shadow["mode"], "paper")
        self.assertEqual(shadow["status"], "running")
        self.assertEqual(shadow["initial_capital"], 100.0)
        self.assertEqual(shadow["settings"]["takerFee"], 0.4)
        self.assertEqual(shadow["settings"]["shadowOfSessionId"], self.live_id)
        self.assertIn(f"Shadow session #{shadow['id']}", self.repo.events("started")[0][2])

    def test_shadow_follows_pause_and_resume(self):
        self.service.pause_session(self.live_id, USER)
        self.assertEqual(self.shadow()["status"], "paused")
        self.service.resume_session(self.live_id, USER)
        self.assertEqual(self.shadow()["status"], "running")

    def test_emergency_stop_pauses_the_shadow(self):
        self.service.emergency_stop(USER, 2)
        self.assertEqual(self.shadow()["status"], "paused")
        self.service.clear_emergency(USER)
        self.assertEqual(self.shadow()["status"], "paused")

    def test_stop_closes_the_shadow_with_the_paper_engine(self):
        self.service.stop_session(self.live_id, USER)
        self.assertEqual(self.shadow_service.stopped, [self.shadow()["id"]])
        self.assertEqual(self.shadow()["status"], "stopped")

    def test_failed_shadow_stop_does_not_hold_back_the_live_stop(self):
        self.shadow_service.fail = True
        updated = self.service.stop_session(self.live_id, USER)
        self.assertEqual(updated["status"], "stopping")
        self.assertEqual(self.shadow()["status"], "running")
        # When the worker has sold the live position, the shadow stops too.
        self.repo.set_live_status(self.live_id, "stopped")
        self.assertEqual(self.shadow()["status"], "stopped")

    def test_comparison_in_the_session_details(self):
        self.repo.list_orders = lambda session_id, limit=200: [live_order(1)]
        self.shadow_service.orders = [shadow_order(11)]
        self.shadow_service.curve = [{"timestamp": "t1", "equity": 100.0}]
        details = {"session": self.repo.get_session(self.live_id), "fills": [],
                   "equity_curve": [{"timestamp": "t1", "equity": 99.0}]}
        comparison = self.service.shadow_comparison(details)
        self.assertEqual(comparison["session"]["id"], self.shadow()["id"])
        self.assertEqual(comparison["orders"][0]["price_deviation_bps"], 50.0)
        self.assertEqual(comparison["equity_difference"]["current_pct"], -1.0)
        self.assertEqual(comparison["shadow_performance"], {"total_net_profit": 1.0})

    def test_session_without_shadow_has_no_comparison(self):
        other = self.repo.add_session(instrument_id=2)
        self.assertIsNone(self.service.shadow_comparison({"session": other}))


if __name__ == "__main__":
    unittest.main()
