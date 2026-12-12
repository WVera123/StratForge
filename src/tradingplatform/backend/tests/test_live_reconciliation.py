# Phase 4d of the Automated Trading Proof of Concept: reconciliation with
# Kraken (research document 6.4.4), the worker heartbeat (6.5.5) and the
# notifications (6.5.6). Same fake exchange and in-memory database as
# test_live_orders (testing level 1, 6.6.1).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import os
import unittest
from datetime import datetime, timedelta, timezone

from test_live_kraken import ok
from test_live_orders import NOW, USER, InMemoryLiveRepository, LiveTestCase

from modules.live_trading import config  # noqa: E402
from modules.live_trading.kraken.pairs import PairCatalog  # noqa: E402
from modules.live_trading.live.engine import LiveTradingService  # noqa: E402
from modules.live_trading.live.reconciliation import PERIODIC_SECONDS, ReconciliationService  # noqa: E402
from modules.live_trading.notifications import NotificationService  # noqa: E402
from modules.live_trading.worker import JOB_RECONCILE, JobRunner  # noqa: E402

TRADE = {"TX-1": {"vol": "0.002", "price": "50010.0", "fee": "0.4", "time": 1765368002.0, "ordertxid": "OABC-1"}}


def closed_order(cl_ord_id, vol_exec="0.002", trades=("TX-1",), status="closed"):
    return {"status": status, "cl_ord_id": cl_ord_id, "vol": "0.002", "vol_exec": vol_exec, "trades": list(trades),
            "fee": "0.4", "cost": "100.02"}


class ReconciliationTestCase(LiveTestCase):
    def setUp(self):
        super().setUp()
        self.tick = 0.0
        self.recon = ReconciliationService(
            self.repo, self.pool, PairCatalog(self.pool.public_client()), self.processor, self.manager._lookup,
            clock=lambda: self.now, monotonic=lambda: self.tick,
        )

    def send_buy(self, answer=None):
        self.kraken.answers["AddOrder"] = answer or ok({"txid": ["OABC-1"]})
        self.signal("buy")
        self.manager.send_pending()
        return self.order()

    def own_position(self, quantity=0.002):
        self.repo.upsert_position(session_id=1, instrument_id=1, quantity=quantity, side="long",
                                  average_entry_price=50000.0, current_price=50000.0, realized_pnl=0.0,
                                  unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.4)


class ReconciliationTests(ReconciliationTestCase):
    def test_nothing_to_compare_is_a_clean_run(self):
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual((run["status"], run["differences"]), ("ok", []))
        self.assertEqual(self.repo.runs[0]["status"], "ok")

    def test_1_fill_missed_by_the_feed_is_taken_over_without_pause(self):
        order = self.send_buy()
        self.now = NOW + timedelta(minutes=2)
        self.kraken.answers["QueryOrders"] = ok({"OABC-1": closed_order(order["client_order_id"])})
        self.kraken.answers["QueryTrades"] = ok(TRADE)

        run = self.recon.reconcile(USER, "periodic")

        self.assertEqual(self.order()["status"], "filled")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertEqual(run["differences"][0]["kind"], "order_status")
        self.assertTrue(run["differences"][0]["explained"])
        self.assertEqual(self.repo.sessions[1]["status"], "running")
        self.assertEqual(self.repo.notified("reconciliation"), [])
        self.assertEqual(len(self.repo.events("reconciliation")), 1)

    def test_after_a_restart_every_difference_pauses(self):
        order = self.send_buy()
        self.now = NOW + timedelta(minutes=2)
        self.kraken.answers["QueryOrders"] = ok({"OABC-1": closed_order(order["client_order_id"])})
        self.kraken.answers["QueryTrades"] = ok(TRADE)

        self.recon.reconcile(USER, "startup")

        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertEqual(len(self.repo.notified("reconciliation")), 1)
        self.assertEqual(self.repo.notified("auto_paused"), [])

    def test_unknown_order_not_at_kraken_after_the_deadline_is_not_placed(self):
        self.send_buy({"error": ["EService:Unavailable"]})
        self.now = NOW + timedelta(minutes=2)
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual(self.order()["status"], "not_placed")
        self.assertTrue(run["differences"][0]["explained"])

    def test_order_still_in_flight_is_left_alone(self):
        self.send_buy({"error": ["EService:Unavailable"]})
        self.recon.reconcile(USER, "periodic")
        self.assertEqual(self.order()["status"], "unknown")
        self.assertEqual(self.kraken.calls("OpenOrders"), [])

    def test_2_execution_of_an_order_seen_as_not_placed_pauses(self):
        order = self.send_buy({"error": ["EService:Unavailable"]})
        self.repo.orders[1].update(status="not_placed")
        self.kraken.answers["ClosedOrders"] = ok({"closed": {"OABC-1": closed_order(order["client_order_id"])},
                                                  "count": 1})
        self.kraken.answers["QueryTrades"] = ok(TRADE)

        run = self.recon.reconcile(USER, "periodic")

        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertEqual(run["differences"][0]["kind"], "missed_execution")
        self.assertFalse(run["differences"][0]["explained"])
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertTrue(self.repo.notified("reconciliation")[0]["action_required"])

    def test_3_coins_sold_by_the_user_lower_the_position_and_pause(self):
        self.own_position(0.002)
        self.kraken.answers["BalanceEx"] = ok({"XXBT": {"balance": "0.0005", "hold_trade": "0"}})

        run = self.recon.reconcile(USER, "periodic")

        self.assertEqual(run["differences"][0]["kind"], "balance_shortfall")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.0005)
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_3_more_coins_than_the_sessions_hold_is_fine(self):
        self.own_position(0.002)
        self.kraken.answers["BalanceEx"] = ok({"XXBT": {"balance": "1.5", "hold_trade": "0"}})
        self.assertEqual(self.recon.reconcile(USER, "periodic")["status"], "ok")

    def test_4_orders_of_the_user_on_kraken_are_counted_as_external(self):
        self.kraken.answers["ClosedOrders"] = ok({"closed": {
            "OUSER-1": {"status": "closed", "vol_exec": "0.1", "trades": ["TU-1"]},
        }, "count": 1})
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual((run["status"], run["external_orders"]), ("ok", 1))
        self.assertEqual(self.repo.sessions[1]["status"], "running")

    def test_order_with_a_stratforge_id_that_was_never_stored_pauses(self):
        self.kraken.answers["ClosedOrders"] = ok({"closed": {
            "OBUG-1": {"status": "closed", "cl_ord_id": "6d1b345e-2821-40e2-ad83-4ecb18a06876",
                       "vol_exec": "0.1", "trades": ["TB-1"]},
        }, "count": 1})
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual(run["external_orders"], 0)
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertIn("did not store", self.repo.sessions[1]["pause_reason"])

    def test_order_with_a_free_text_id_of_another_tool_is_external(self):
        self.kraken.answers["ClosedOrders"] = ok({"closed": {
            "OTOOL-1": {"status": "closed", "cl_ord_id": "mybot-42", "vol_exec": "0.1", "trades": ["TT-1"]},
        }, "count": 1})
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual((run["status"], run["external_orders"]), ("ok", 1))
        self.assertEqual(self.repo.sessions[1]["status"], "running")

    def test_closed_orders_are_read_page_by_page(self):
        self.kraken.answers["ClosedOrders"] = [ok({"closed": {f"O{i}": {"vol_exec": "0"} for i in range(50)},
                                                   "count": 60}),
                                               ok({"closed": {"O60": {"vol_exec": "0"}}, "count": 60})]
        self.recon.reconcile(USER, "periodic")
        self.assertEqual(len(self.kraken.calls("ClosedOrders")), 2)
        self.assertIn("ofs=50", self.kraken.calls("ClosedOrders")[1].content.decode())

    def test_kraken_error_makes_the_run_fail(self):
        self.kraken.answers["ClosedOrders"] = {"error": ["EService:Unavailable"]}
        run = self.recon.reconcile(USER, "periodic")
        self.assertEqual(run["status"], "failed")
        self.assertEqual(self.repo.runs[0]["status"], "failed")


class TriggerTests(ReconciliationTestCase):
    def test_reconnect_request_is_run_by_the_loop(self):
        self.recon.request(USER, "reconnect")
        self.recon.run_once()
        self.assertEqual([r["trigger"] for r in self.repo.runs], ["reconnect"])
        self.recon.run_once()
        self.assertEqual(len(self.repo.runs), 1)

    def test_finished_order_triggers_a_run(self):
        self.send_buy({"error": ["EOrder:Invalid order"]})
        self.recon.run_once()
        self.assertEqual([r["trigger"] for r in self.repo.runs], ["order"])

    def test_periodic_run_every_five_minutes(self):
        self.recon.run_once()
        self.assertEqual(self.repo.runs, [])
        self.tick = PERIODIC_SECONDS
        self.recon.run_once()
        self.assertEqual([r["trigger"] for r in self.repo.runs], ["periodic"])

    def test_resume_job_runs_a_reconciliation_in_the_worker(self):
        class Jobs:
            def __init__(inner):
                inner.finished = None

            def claim_next(inner):
                return {"id": 1, "user_id": USER, "kind": JOB_RECONCILE, "params": {"trigger": "resume"},
                        "created_at": datetime.now(timezone.utc)}

            def finish(inner, job_id, result=None, error=None):
                inner.finished = (result, error)

        jobs = Jobs()
        JobRunner(jobs, None, None, b"", pool=self.pool, reconciler=self.recon).run_once()
        result, error = jobs.finished
        self.assertIsNone(error)
        self.assertEqual((result["trigger"], result["status"]), ("resume", "ok"))


class NotificationTests(LiveTestCase):
    def test_automatic_pause_asks_for_action(self):
        os.environ["LIVE_TRADING_ENABLED"] = "false"
        self.signal("buy")
        self.manager.send_pending()
        notification = self.repo.notified("auto_paused")[0]
        self.assertTrue(notification["action_required"])
        self.assertEqual(notification["session_id"], 1)

    def test_executed_order_is_information_only(self):
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})
        self.signal("buy")
        self.manager.send_pending()
        self.processor.handle_execution(USER, self.execution_event(self.order()))
        notification = self.repo.notified("order_filled")[0]
        self.assertFalse(notification["action_required"])

    def test_loss_limit_has_its_own_kind(self):
        self.repo.sessions[1].update(cash=80.0)
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})
        self.signal("buy")
        self.manager.send_pending()
        self.assertEqual(len(self.repo.notified("loss_limit")), 1)

    def test_emergency_stop_is_confirmed(self):
        service = LiveTradingService(repository=self.repo, strategy_repository=object(), market_data_repository=object())
        service.emergency_stop(USER, 2)
        self.assertTrue(self.repo.notified("emergency_stop")[0]["action_required"])


class NotificationServiceTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryLiveRepository()
        self.repo.add_session()
        self.service = NotificationService(self.repo, clock=lambda: NOW, api_version=lambda: "v1")

    def beat(self, seconds_ago, version="v1"):
        self.repo.heartbeat = {"last_seen": NOW - timedelta(seconds=seconds_ago), "started_at": NOW - timedelta(hours=1),
                               "live_trading_enabled": False, "db_now": NOW, "version": version}

    def test_version_is_compared_with_the_api(self):
        self.beat(5)
        self.assertTrue(self.service.worker_status()["version_match"])
        self.beat(5, version="v0")
        status = self.service.worker_status()
        self.assertFalse(status["version_match"])
        self.assertEqual((status["version"], status["api_version"]), ("v0", "v1"))

    def test_worker_without_version_does_not_match(self):
        # A worker from before RISK-27 writes no version.
        self.beat(5, version=None)
        self.assertFalse(self.service.worker_status()["version_match"])

    def test_worker_alive(self):
        self.beat(15)
        self.service.check_worker()
        self.assertTrue(self.service.worker_status()["alive"])
        self.assertEqual(self.repo.notifications, [])

    def test_worker_down_is_reported_once_per_outage(self):
        self.beat(config.HEARTBEAT_TIMEOUT_SECONDS + 1)
        self.service.check_worker()
        self.service.check_worker()
        self.assertEqual(len(self.repo.notified("worker_down")), 1)
        self.assertTrue(self.repo.notified("worker_down")[0]["action_required"])

    def test_worker_that_never_started_is_reported(self):
        self.service.check_worker()
        self.assertEqual(len(self.repo.notified("worker_down")), 1)

    def test_no_report_without_live_sessions(self):
        self.repo.sessions[1]["status"] = "stopped"
        self.service.check_worker()
        self.assertEqual(self.repo.notifications, [])


if __name__ == "__main__":
    unittest.main()
