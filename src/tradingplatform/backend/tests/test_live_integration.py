# Phase 5 of Automated Trading: the integration in the StratForge backend.
# The confirmation before going live (costs, checklist, mandate, research
# document 6.5.1 and 6.5.6), the comparison with the expected price (AT-10)
# and the router in the main app. Same fakes as test_live_orders.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import unittest
from datetime import datetime, timedelta, timezone

from test_live_orders import USER, StartSessionTests

from modules.live_trading.live import checklist  # noqa: E402
from modules.live_trading.live.engine import price_deviation_pct  # noqa: E402


def paper(days=20.0, net=12.5, drawdown=4.0):
    return {"session_id": 9, "days": days, "net_result": net, "max_drawdown_pct": drawdown}


def keys(items, passed):
    return [item["key"] for item in items if item["passed"] is passed]


class ChecklistTests(unittest.TestCase):
    def test_round_trip_costs_match_the_research_table(self):
        costs = checklist.round_trip_costs(0.80, 0.05)
        self.assertAlmostEqual(costs["round_trip_cost_pct"], 1.70)
        self.assertAlmostEqual(costs["warning_threshold_pct"], 3.40)

    def test_everything_met(self):
        items = checklist.build_checklist(30, paper(), backtest_drawdown_pct=4.0)
        self.assertEqual(keys(items, False), [])

    def test_criteria_that_are_not_met(self):
        items = checklist.build_checklist(29, paper(days=13.9, net=-1.0, drawdown=6.1), backtest_drawdown_pct=4.0)
        self.assertEqual(keys(items, False), [checklist.PAPER_TRADES, checklist.PAPER_DAYS,
                                              checklist.PAPER_NET_RESULT, checklist.PAPER_DRAWDOWN])

    def test_without_paper_session_or_backtest_the_criteria_are_not_met(self):
        items = checklist.build_checklist(40, None, backtest_drawdown_pct=None)
        self.assertEqual(keys(items, True), [checklist.PAPER_TRADES])

    def test_labels_describe_what_was_found(self):
        items = {item["key"]: item for item in checklist.build_checklist(3, paper(net=-910.94), 4.0)}
        self.assertIn("not positive", items[checklist.PAPER_NET_RESULT]["label"])
        self.assertIn("Fewer than", items[checklist.PAPER_TRADES]["label"])

    def test_drawdown_limit_is_at_most_100_percent(self):
        items = {item["key"]: item for item in checklist.build_checklist(30, paper(drawdown=10.86), 99.98)}
        self.assertEqual(items[checklist.PAPER_DRAWDOWN]["limit"], 100.0)
        self.assertEqual(items[checklist.PAPER_DRAWDOWN]["backtest"], 99.98)

    def test_funds_on_kraken(self):
        def funds(available):
            items = checklist.build_checklist(30, paper(), 4.0, amount=100, available_quote=available)
            return next(item for item in items if item["key"] == checklist.KRAKEN_FUNDS)["passed"]

        self.assertTrue(funds(100.0))
        self.assertFalse(funds(99.99))
        self.assertFalse(funds(None))

    def test_unconfirmed_items(self):
        items = checklist.build_checklist(3, paper(net=-1.0), backtest_drawdown_pct=4.0)
        self.assertEqual(checklist.unconfirmed(items, False, []), [checklist.PAPER_TRADES, checklist.PAPER_NET_RESULT])
        self.assertEqual(checklist.unconfirmed(items, True, [checklist.PAPER_NET_RESULT]), [])

    def test_paper_summary_counts_the_days_until_the_stop(self):
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        summary = checklist.paper_summary({
            "session": {"id": 9, "status": "stopped", "started_at": start, "stopped_at": start + timedelta(days=15)},
            "performance": {"total_net_profit": 3.0, "max_drawdown_percentage": 2.0, "number_of_trades": 12},
        })
        self.assertEqual((summary["days"], summary["net_result"], summary["trades"]), (15.0, 3.0, 12))
        self.assertIsNone(checklist.paper_summary(None))


class PriceDeviationTests(unittest.TestCase):
    def test_positive_is_worse_for_the_user(self):
        self.assertAlmostEqual(price_deviation_pct({"side": "buy", "expected_price": 100, "fill_price": 101}), 1.0)
        self.assertAlmostEqual(price_deviation_pct({"side": "sell", "expected_price": 100, "fill_price": 99}), 1.0)
        self.assertAlmostEqual(price_deviation_pct({"side": "sell", "expected_price": 100, "fill_price": 101}), -1.0)

    def test_without_a_fill_there_is_no_deviation(self):
        self.assertIsNone(price_deviation_pct({"side": "buy", "expected_price": 100, "fill_price": None}))
        self.assertIsNone(price_deviation_pct({"side": "buy", "expected_price": None, "fill_price": 100}))


class PreviewAndMandateTests(unittest.TestCase):
    setUp = StartSessionTests.setUp
    tearDown = StartSessionTests.tearDown
    start = StartSessionTests.start

    def test_preview_shows_costs_limits_and_checklist(self):
        preview = self.service.start_preview(USER, 3, 200.0, 0.4, paper(), backtest_drawdown_pct=4.0,
                                             available_quote=500.0)
        self.assertEqual(preview["amount"], 200.0)
        self.assertAlmostEqual(preview["costs"]["round_trip_cost_pct"], 0.8)
        self.assertEqual(preview["limits"]["maxOrderAmount"], 200.0)
        self.assertEqual(preview["max_loss"], {"daily": 10.0, "session": 30.0})
        self.assertEqual(keys(preview["checklist"], False), [])
        self.assertFalse(preview["emergency_stop_active"])

    def test_mandate_records_the_paper_session_and_the_confirmed_items(self):
        session = self.start(paper_session_id=9, confirmed_checklist=[checklist.PAPER_DAYS])
        self.assertEqual(session["settings"]["paperSessionId"], 9)
        self.assertEqual(session["settings"]["confirmedChecklist"], [checklist.PAPER_DAYS])
        mandate = self.repo.events("started")[0][2]
        self.assertIn("paper session 9", mandate)
        self.assertIn(checklist.PAPER_DAYS, mandate)


class RouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from api.routers import LiveTradingRouter as api
        from modules.auth.services.token_service import create_access_token

        app = FastAPI()
        app.include_router(api.router)
        cls.api = api
        cls.create_access_token = staticmethod(create_access_token)
        cls.client = TestClient(app)

    def setUp(self):
        StartSessionTests.setUp(self)
        self.repo.latest_paper_session_id = lambda user_id, strategy_id: 9
        self.repo.latest_backtest_drawdown = lambda strategy_id: 4.0
        self.details = {
            "session": {"id": 9, "strategy_id": 3, "status": "running",
                        "started_at": datetime.now(timezone.utc) - timedelta(days=3)},
            "performance": {"total_net_profit": 5.0, "max_drawdown_percentage": 1.0, "number_of_trades": 40},
        }

        class Paper:
            def get_session_details(inner, session_id, user_id):
                return self.details

        self._saved = (self.api.live_service, self.api.paper_trading_service, self.api._run_job)
        self._saved_notifications = self.api.notification_service
        self.api.live_service = self.service
        self.api.paper_trading_service = Paper()
        self.api._run_job = lambda user_id, kind, params: {"taker_fee_pct": "0.4", "available_quote": "1000"}
        self.worker = {"alive": True, "version": "abc", "api_version": "abc", "version_match": True}

        class Notifications:
            def worker_status(inner):
                return self.worker

        self.api.notification_service = Notifications()

    def tearDown(self):
        self.api.live_service, self.api.paper_trading_service, self.api._run_job = self._saved
        self.api.notification_service = self._saved_notifications
        StartSessionTests.tearDown(self)

    def headers(self, mfa_minutes_ago=1):
        now = datetime.now(timezone.utc)
        token = self.create_access_token(USER, now, mfa_at=now - timedelta(minutes=mfa_minutes_ago))
        return {"Authorization": f"Bearer {token}"}

    def body(self, **overrides):
        body = {"strategy_id": 3, "amount": 100, "confirm_real_money": True}
        body.update(overrides)
        return body

    def test_preview(self):
        response = self.client.get("/live-trading/start-preview?strategy_id=3&amount=100", headers=self.headers())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["paper"]["session_id"], 9)
        self.assertEqual(keys(response.json()["checklist"], False), [checklist.PAPER_DAYS])

    def test_too_little_on_kraken_must_be_confirmed(self):
        self.api._run_job = lambda user_id, kind, params: {"taker_fee_pct": "0.4", "available_quote": "50"}
        response = self.client.post(
            "/live-trading/sessions", headers=self.headers(),
            json=self.body(paper_session_id=9, acknowledged_checklist=[checklist.PAPER_DAYS]),
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["unconfirmed"], [checklist.KRAKEN_FUNDS])

    def test_start_needs_recent_2fa(self):
        response = self.client.post("/live-trading/sessions", json=self.body(), headers=self.headers(30))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "step_up_required")

    def test_unconfirmed_checklist_item_refuses_the_start(self):
        response = self.client.post("/live-trading/sessions", json=self.body(), headers=self.headers())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["code"], "checklist_unconfirmed")
        self.assertEqual(response.json()["detail"]["unconfirmed"], [checklist.PAPER_DAYS])
        self.assertEqual(self.repo.events("started"), [])

    def test_confirmed_checklist_starts_the_session(self):
        response = self.client.post(
            "/live-trading/sessions", headers=self.headers(),
            json=self.body(paper_session_id=9, acknowledged_checklist=[checklist.PAPER_DAYS]),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["settings"]["paperSessionId"], 9)
        self.assertEqual(response.json()["settings"]["confirmedChecklist"], [checklist.PAPER_DAYS])

    def test_paper_session_of_another_strategy_is_refused(self):
        self.details["session"]["strategy_id"] = 4
        response = self.client.post(
            "/live-trading/sessions", headers=self.headers(),
            json=self.body(paper_session_id=9, acknowledged_checklist=[checklist.PAPER_DAYS]),
        )
        self.assertEqual(response.status_code, 409)

    def test_emergency_stop_needs_no_recent_2fa(self):
        response = self.client.post(
            "/live-trading/emergency-stop", json={"level": 1, "confirm": True}, headers=self.headers(30),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["active"])

    def test_without_worker_the_preview_fails_at_once(self):
        # The real _run_job: a linked account, but no heartbeat of the worker.
        self.api._run_job = self._saved[2]

        class Credentials:
            def status(inner, user_id):
                return {"linked": True}

        class Notifications:
            def worker_status(inner):
                return {"alive": False}

        saved_credentials = self.api.credential_service
        self.api.credential_service = Credentials()
        self.api.notification_service = Notifications()
        try:
            response = self.client.get("/live-trading/start-preview?strategy_id=3&amount=100", headers=self.headers())
        finally:
            self.api.credential_service = saved_credentials
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "worker_not_running")

    def test_other_worker_version_refuses_preview_and_start(self):
        # RISK-27: a deployment that reached only the API or only the worker.
        self.worker.update(version="old", version_match=False)
        preview = self.client.get("/live-trading/start-preview?strategy_id=3&amount=100", headers=self.headers())
        start = self.client.post(
            "/live-trading/sessions", headers=self.headers(),
            json=self.body(paper_session_id=9, acknowledged_checklist=[checklist.PAPER_DAYS]),
        )
        for response in (preview, start):
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["detail"]["code"], "version_mismatch")
            self.assertEqual(response.json()["detail"]["worker_version"], "old")
        self.assertEqual(self.repo.events("started"), [])

    def test_other_worker_version_refuses_resume(self):
        session_id = self.client.post(
            "/live-trading/sessions", headers=self.headers(),
            json=self.body(paper_session_id=9, acknowledged_checklist=[checklist.PAPER_DAYS]),
        ).json()["id"]
        self.client.post(f"/live-trading/sessions/{session_id}/pause", headers=self.headers())
        self.worker.update(version="old", version_match=False)
        response = self.client.post(f"/live-trading/sessions/{session_id}/resume", headers=self.headers())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["code"], "version_mismatch")

    def test_limits_have_no_system_maximum(self):
        response = self.client.get("/live-trading/limits", headers=self.headers())
        self.assertNotIn("system", response.json())


if __name__ == "__main__":
    unittest.main()
