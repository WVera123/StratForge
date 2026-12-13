# End-to-end checks through the real API routes that every user only sees
# and uses their own data: a strategy is stored with the id of the logged-in
# user, and another user can not read, edit, delete, backtest or paper trade
# it. The database is replaced by in-memory stores.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import os
import sys
import types
import unittest
from datetime import datetime, timezone

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

os.environ.setdefault("JWT_SECRET", "test-secret-that-is-at-least-32-characters-long")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from api.routers import BacktestRouter, PaperTradingRouter, SettingsRouter, StrategyRouter  # noqa: E402
from domain_models.strategy_entity import StrategyEntity  # noqa: E402
from modules.auth.services.token_service import create_access_token  # noqa: E402

ANN, BOB = 1, 2

STRATEGY_BODY = {
    "title": "Ann's breakout",
    "crypto1": 1,
    "crypto2": None,
    "timeframe": "1h",
    "principle": "rule_based",
    "start_date": "2025-01-01",
    "split": 0.7,
    "parameters": {"tokens": []},
}


class InMemoryStrategies:
    def __init__(self):
        self.rows = {}

    def create_strategy(self, user_id, title, crypto1, crypto2, timeframe, principle, start_date, split, parameters, **_):
        strategy_id = len(self.rows) + 1
        now = datetime.now(timezone.utc)
        self.rows[strategy_id] = StrategyEntity.from_dict({
            "id": strategy_id, "user_id": user_id, "title": title, "principle": principle,
            "crypto1": crypto1, "crypto2": crypto2, "timeframe": timeframe, "start_date": start_date,
            "split": split, "parameters": parameters, "created_at": now, "updated_at": now,
        })
        return self.rows[strategy_id]

    def get_strategy_by_id(self, strategy_id):
        if strategy_id not in self.rows:
            raise ValueError(f"Strategy with id {strategy_id} was not found.")
        return self.rows[strategy_id]

    def get_strategies(self, user_id=None):
        return [s for s in self.rows.values() if user_id is None or s.user_id == user_id]

    def edit_strategy(self, strategy_id, user_id, title, **_):
        self.rows[strategy_id].title = title
        self.rows[strategy_id].user_id = user_id
        return self.rows[strategy_id]

    def delete_strategy(self, strategy_id):
        del self.rows[strategy_id]
        return {"id": strategy_id}


class InMemorySettings:
    def __init__(self):
        self.rows = {}

    def get_settings(self, user_id):
        return dict(self.rows.get(user_id, {}))

    def save_settings(self, user_id, settings_data):
        self.rows[user_id] = dict(settings_data)
        return settings_data


class RecordingBacktestHistory:
    def __init__(self):
        self.calls = []

    def get_backtest_history(self, strategy_id, user_id):
        self.calls.append(("history", strategy_id, user_id))
        return []

    def get_backtest_by_id(self, backtest_id, user_id):
        self.calls.append(("detail", backtest_id, user_id))
        return None


class RecordingPaperSessions:
    def __init__(self):
        self.calls = []

    def list_sessions(self, user_id, status=None, include_shadows=False):
        self.calls.append(user_id)
        return []


def auth(user_id):
    now = datetime.now(timezone.utc)
    return {"Authorization": f"Bearer {create_access_token(user_id, now, mfa_at=now)}"}


class OwnershipApiTests(unittest.TestCase):
    def setUp(self):
        self.strategies = InMemoryStrategies()
        self.settings = InMemorySettings()
        self.history = RecordingBacktestHistory()
        self.sessions = RecordingPaperSessions()

        self.replaced = [
            (StrategyRouter.strategy_service, "repository", self.strategies),
            (BacktestRouter.backtest_service, "repository", self.strategies),
            (BacktestRouter.backtest_history_service, "repository", self.history),
            (SettingsRouter.settings_service, "repository", self.settings),
            (PaperTradingRouter.paper_trading_service, "strategy_repository", self.strategies),
            (PaperTradingRouter.paper_trading_service, "repository", self.sessions),
        ]
        self.originals = [(obj, name, getattr(obj, name)) for obj, name, _ in self.replaced]
        for obj, name, value in self.replaced:
            setattr(obj, name, value)

        self.client = TestClient(main.app)

    def tearDown(self):
        for obj, name, value in self.originals:
            setattr(obj, name, value)

    def create_as_ann(self):
        body = {**STRATEGY_BODY, "user_id": BOB}
        response = self.client.post("/strategies/create", json=body, headers=auth(ANN))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["id"]

    def test_every_data_route_needs_a_login(self):
        routes = [
            ("get", "/strategies/get"), ("get", "/strategies/1"), ("post", "/strategies/create"),
            ("post", "/strategies/edit/1"), ("post", "/strategies/delete/1"),
            ("post", "/backtests"), ("get", "/backtests/history?strategy_id=1"),
            ("post", "/strategies/preview"), ("get", "/settings"), ("post", "/settings"),
            ("get", "/paper-trading/sessions/get"), ("post", "/paper-trading/sessions/start?strategy_id=1"),
            ("get", "/currencies"), ("get", "/principles"), ("get", "/strategies/rule_based/parameters"),
        ]
        for method, path in routes:
            with self.subTest(path=path):
                response = getattr(self.client, method)(path, headers={"user-id": str(ANN)})
                self.assertEqual(response.status_code, 401)

    def test_strategy_is_saved_with_the_logged_in_user_not_the_body(self):
        strategy_id = self.create_as_ann()
        self.assertEqual(self.strategies.rows[strategy_id].user_id, ANN)

    def test_only_the_owner_sees_the_strategy(self):
        strategy_id = self.create_as_ann()

        ann_list = self.client.get("/strategies/get", headers=auth(ANN)).json()
        bob_list = self.client.get("/strategies/get", headers=auth(BOB)).json()
        self.assertEqual([s["id"] for s in ann_list], [strategy_id])
        self.assertEqual(bob_list, [])

        self.assertEqual(self.client.get(f"/strategies/{strategy_id}", headers=auth(ANN)).status_code, 200)
        self.assertEqual(self.client.get(f"/strategies/{strategy_id}", headers=auth(BOB)).status_code, 404)

    def test_other_user_can_not_edit_or_delete(self):
        strategy_id = self.create_as_ann()
        edit = {**STRATEGY_BODY, "title": "Taken over"}

        self.assertEqual(self.client.post(f"/strategies/edit/{strategy_id}", json=edit, headers=auth(BOB)).status_code, 404)
        self.assertEqual(self.client.post(f"/strategies/delete/{strategy_id}", headers=auth(BOB)).status_code, 404)
        self.assertEqual(self.strategies.rows[strategy_id].title, STRATEGY_BODY["title"])

        self.assertEqual(self.client.post(f"/strategies/edit/{strategy_id}", json=edit, headers=auth(ANN)).status_code, 200)
        self.assertEqual(self.strategies.rows[strategy_id].user_id, ANN)
        self.assertEqual(self.client.post(f"/strategies/delete/{strategy_id}", headers=auth(ANN)).status_code, 200)

    def test_other_user_can_not_backtest_the_strategy(self):
        strategy_id = self.create_as_ann()
        backtest = {
            "strategy_id": strategy_id, "crypto1": 1, "timeframe": "1h",
            "train_start_date": "2025-01-01", "train_end_date": "2025-06-01",
            "test_start_date": "2025-06-01", "test_end_date": "2025-09-01",
        }
        sensitivity = {"strategy_id": strategy_id, "start_date": "2025-01-01", "end_date": "2025-06-01"}

        self.assertEqual(self.client.post("/backtests", json=backtest, headers=auth(BOB)).status_code, 403)
        self.assertEqual(
            self.client.post("/backtests/sensitivity/slippage", json=sensitivity, headers=auth(BOB)).status_code, 403
        )

    def test_backtest_history_is_filtered_on_the_logged_in_user(self):
        self.client.get("/backtests/history?strategy_id=5", headers=auth(BOB))
        self.client.get("/backtests/history/9", headers=auth(BOB))
        self.assertEqual(self.history.calls, [("history", 5, BOB), ("detail", 9, BOB)])

    def test_other_user_can_not_paper_trade_the_strategy(self):
        strategy_id = self.create_as_ann()
        response = self.client.post(f"/paper-trading/sessions/start?strategy_id={strategy_id}", headers=auth(BOB))
        self.assertEqual(response.status_code, 403)

    def test_paper_sessions_are_listed_for_the_logged_in_user(self):
        self.client.get("/paper-trading/sessions/get", headers=auth(BOB))
        self.assertEqual(self.sessions.calls, [BOB])

    def test_settings_are_per_user(self):
        saved = {"initialCapital": 2500, "takerFee": 0.26, "makerFee": 0.16, "slippage": 0.05}
        self.assertEqual(self.client.post("/settings", json=saved, headers=auth(ANN)).status_code, 200)

        self.assertEqual(self.client.get("/settings", headers=auth(ANN)).json()["initialCapital"], 2500)
        self.assertEqual(self.client.get("/settings", headers=auth(BOB)).json(), {})
        self.assertEqual(list(self.settings.rows), [ANN])


if __name__ == "__main__":
    unittest.main()
