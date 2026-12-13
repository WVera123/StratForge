# Phase 4a and 4b of the Automated Trading Proof of Concept: live orders from
# a strategy signal, sending them once, resolving unclear outcomes, and
# booking the fills Kraken reports. Kraken is the fake exchange from
# test_live_kraken, the database an in-memory store (testing level 1, 6.6.1).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import asyncio
import json
import os
import unittest
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from test_live_kraken import FakeKraken, ok  # noqa: F401  (also sets up the stubs)

import httpx  # noqa: E402

from modules.execution.models import Quote  # noqa: E402
from modules.execution import order_limits  # noqa: E402

from modules.live_trading.kraken.pairs import PairCatalog  # noqa: E402
from modules.live_trading.live import status as order_status  # noqa: E402
from modules.live_trading.live.engine import LiveSessionRefused, LiveTradingService  # noqa: E402
from modules.live_trading.live.execution import LiveExecutionService  # noqa: E402
from modules.live_trading.live.listener import ExecutionsListener, subscribe_message  # noqa: E402
from modules.live_trading.live.orders import OrderManager  # noqa: E402
from modules.live_trading.live.processing import ExecutionProcessor  # noqa: E402
from modules.live_trading.live.repository import SHADOW_STATUS  # noqa: E402

USER = 7
BTC = 1
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
QUOTE = Quote(bid=49990.0, ask=50000.0, timestamp=NOW)


def currencies():
    return [{"id": BTC, "symbol": "BTC/USD"}]


class InMemoryLiveRepository:
    def __init__(self):
        self.sessions = {}
        self.positions = {}
        self.orders = {}
        self.fills = {}
        self.trades = []
        self.activity = []
        self.paper_round_trips = 40
        self.paper_rates = (0, 0)
        self.emergency = {}
        self.exposure = 0.0
        self.notifications = []
        self.runs = []
        self.heartbeat = None
        # Shadow sessions per live session id (AT-14), apart from the live ones.
        self.shadows = {}

    @contextmanager
    def transaction(self):
        yield "tx"

    # sessions
    def add_session(self, **overrides):
        session_id = len(self.sessions) + 1
        session = {
            "id": session_id, "user_id": USER, "status": "running", "principle": "rule_based",
            "timeframe": "1m", "instrument_id": BTC, "instrument2_id": None, "initial_capital": 100.0,
            "cash": 100.0, "realized_pnl": 0.0, "equity": 100.0, "created_at": NOW - timedelta(hours=1),
            "settings": {"initialCapital": 100.0, "takerFee": 0.4, "slippage": 0.0,
                         "positionAllocation": 1.0, "positionSizing": "fixed"},
            "pause_reason": None,
        }
        session.update(overrides)
        self.sessions[session_id] = session
        return session

    def get_session(self, session_id, user_id=None, conn=None, for_update=False):
        session = self.sessions.get(int(session_id))
        if session is None or (user_id is not None and session["user_id"] != user_id):
            return None
        return dict(session)

    def list_live_sessions(self, statuses, user_id=None):
        return [dict(s) for s in self.sessions.values()
                if s["status"] in statuses and (user_id is None or s["user_id"] == user_id)]

    def set_live_status(self, session_id, status, *, reason=None, conn=None):
        session = self.sessions[int(session_id)]
        session["status"] = status
        session["pause_reason"] = reason if status == "paused" else None
        self.sync_shadow(int(session_id), status)
        return dict(session)

    def create_shadow_session(self, live_session_id, conn=None):
        live = self.sessions[int(live_session_id)]
        shadow = {**live, "id": 1000 + int(live_session_id), "mode": "paper", "status": "running",
                  "shadow_of_session_id": int(live_session_id),
                  "settings": {**live["settings"], "shadowOfSessionId": int(live_session_id)}}
        self.shadows[int(live_session_id)] = shadow
        return dict(shadow)

    def get_shadow_session(self, live_session_id, conn=None):
        shadow = self.shadows.get(int(live_session_id))
        return dict(shadow) if shadow else None

    def sync_shadow(self, live_session_id, live_status, conn=None):
        shadow = self.shadows.get(int(live_session_id))
        target = SHADOW_STATUS.get(live_status)
        if shadow and target and shadow["status"] != "stopped":
            shadow["status"] = target

    def update_session_status(self, session_id, status, conn=None):
        return self.set_live_status(session_id, status)

    def update_session_portfolio(self, session_id, *, cash, realized_pnl, unrealized_pnl, equity, timestamp=None, conn=None):
        self.sessions[int(session_id)].update(cash=cash, realized_pnl=realized_pnl, equity=equity)

    def add_activity(self, session_id, event_type, description, conn=None):
        self.activity.append((session_id, event_type, description))

    def events(self, event_type):
        return [a for a in self.activity if a[1] == event_type]

    # positions and trades
    def get_positions(self, session_id, conn=None):
        return [dict(p) for (sid, _), p in self.positions.items() if sid == session_id]

    def upsert_position(self, *, session_id, instrument_id, conn=None, **fields):
        self.positions[(session_id, instrument_id)] = {"session_id": session_id, "instrument_id": instrument_id, **fields}

    def create_trade(self, *, session_id, conn=None, **trade):
        self.trades.append({"session_id": session_id, **trade})

    def position_quantity(self, session_id=1):
        return self.positions.get((session_id, BTC), {}).get("quantity", 0.0)

    # orders
    def create_live_order(self, conn, **fields):
        order_id = len(self.orders) + 1
        order = {
            "id": order_id, "status": "pending", "fill_price": None, "fee": 0.0, "slippage": 0.0,
            "filled_quantity": 0.0, "created_at": NOW, "sent_at": None, "deadline": None,
            "exchange_order_id": None, "lookup_attempts": 0, "acknowledged_at": None, "finished_at": None,
            "status_reason": None, "updated_at": NOW, **fields,
        }
        self.orders[order_id] = order
        return dict(order)

    def _with_session(self, order):
        session = self.sessions[order["session_id"]]
        return {**order, "user_id": session["user_id"], "session_status": session["status"]}

    def get_unfinished_orders(self, session_id, conn=None):
        return [dict(o) for o in self.orders.values()
                if o["session_id"] == session_id and o["status"] in order_status.UNFINISHED]

    def find_order(self, *, order_id=None, client_order_id=None, exchange_order_id=None, conn=None, for_update=False):
        for order in self.orders.values():
            if (order_id is not None and order["id"] == order_id) \
                    or (client_order_id and str(order["client_order_id"]) == str(client_order_id)) \
                    or (exchange_order_id and order["exchange_order_id"] == exchange_order_id):
                return self._with_session(order)
        return None

    def orders_to_send(self):
        return [self._with_session(o) for o in self.orders.values() if o["status"] == "pending" and o["sent_at"] is None]

    def mark_order_sent(self, order_id, sent_at, deadline):
        order = self.orders[order_id]
        if order["status"] != "pending" or order["sent_at"] is not None:
            return False
        order.update(sent_at=sent_at, deadline=deadline)
        return True

    def update_order(self, order_id, conn=None, **fields):
        self.orders[order_id].update(fields)

    def orders_to_check(self, deadline_before, stale_before):
        return [
            self._with_session(o) for o in self.orders.values()
            if (o["status"] in ("pending", "unknown") and o["sent_at"] and o["deadline"] < deadline_before)
            or (o["status"] in ("open", "partially_filled") and o["updated_at"] < stale_before)
        ]

    def record_fill(self, conn, *, exec_id, **fields):
        if exec_id in self.fills:
            return False
        self.fills[exec_id] = fields
        return True

    def list_fills(self, session_id):
        return list(self.fills.values())

    def instrument_symbol(self, instrument_id):
        return "BTC/USD"

    def users_with_live_activity(self):
        return sorted({s["user_id"] for s in self.sessions.values() if s["status"] != "stopped"})

    def count_paper_round_trips(self, user_id, strategy_id):
        return self.paper_round_trips

    def create_session(self, *, user_id, strategy, settings, **_):
        return self.add_session(user_id=user_id, instrument_id=strategy["crypto1"], settings=settings,
                                initial_capital=settings["initialCapital"], cash=settings["initialCapital"])

    # risk and emergency stop
    def set_risk_limits(self, session_id, limits, conn=None):
        self.sessions[int(session_id)]["risk_limits"] = dict(limits)

    def set_risk_state(self, session_id, state, conn=None):
        self.sessions[int(session_id)]["risk_state"] = dict(state)

    def count_sent_orders(self, session_id, since):
        return sum(1 for o in self.orders.values()
                   if o["session_id"] == session_id and o["sent_at"] is not None and o["sent_at"] >= since)

    def user_exposure(self, user_id, exclude_session_id=None):
        return self.exposure

    def last_finished_orders(self, session_id, limit, conn=None):
        finished = [dict(o) for o in self.orders.values()
                    if o["session_id"] == session_id and o["status"] in order_status.FINISHED]
        return sorted(finished, key=lambda o: o["id"], reverse=True)[:limit]

    def paper_order_rates(self, user_id, strategy_id):
        return self.paper_rates

    def get_emergency(self, user_id, conn=None):
        level = self.emergency.get(user_id)
        return {"user_id": user_id, "level": level, "emergency_at": NOW} if level else None

    def set_emergency(self, user_id, level, conn=None):
        self.emergency[user_id] = max(self.emergency.get(user_id) or 0, level)

    def clear_emergency(self, user_id, conn=None):
        self.emergency.pop(user_id, None)

    # notifications, heartbeat, reconciliation
    def add_notification(self, user_id, kind, title, message, *, session_id=None, action_required=False, dedup_key=None,
                         conn=None):
        if dedup_key and any(n["user_id"] == user_id and n["dedup_key"] == dedup_key for n in self.notifications):
            return False
        self.notifications.append({
            "id": len(self.notifications) + 1, "user_id": user_id, "kind": kind, "title": title,
            "message": message, "session_id": session_id, "action_required": action_required,
            "dedup_key": dedup_key, "read_at": None,
        })
        return True

    def notified(self, kind):
        return [n for n in self.notifications if n["kind"] == kind]

    def get_heartbeat(self, name):
        return self.heartbeat

    def users_with_active_live_sessions(self):
        return sorted({s["user_id"] for s in self.sessions.values() if s["status"] != "stopped"})

    def start_reconciliation(self, user_id, trigger):
        self.runs.append({"user_id": user_id, "trigger": trigger, "status": "running", "started_at": NOW})
        return len(self.runs)

    def finish_reconciliation(self, run_id, status, differences, external_orders, error):
        self.runs[run_id - 1].update(status=status, differences=differences, external_orders=external_orders,
                                     error=error)

    def last_reconciliation_start(self, user_id):
        return None

    def first_live_session_start(self, user_id):
        return min((s["created_at"] for s in self.sessions.values() if s["user_id"] == user_id), default=None)

    def sent_unfinished_orders(self, user_id):
        return [self._with_session(o) for o in self.orders.values()
                if o["sent_at"] is not None and o["status"] in order_status.UNFINISHED
                and self.sessions[o["session_id"]]["user_id"] == user_id]

    def users_with_finished_orders(self, since):
        return sorted({self.sessions[o["session_id"]]["user_id"] for o in self.orders.values()
                       if o.get("finished_at") and o["sent_at"] is not None and o["finished_at"] >= since})

    def set_position_quantity(self, session_id, instrument_id, quantity, conn=None):
        self.positions[(session_id, instrument_id)]["quantity"] = quantity

    def get_latest_market_candle(self, instrument_id, timeframe):
        return {"close": 50000.0, "timestamp": NOW}

    def list_sessions(self, user_id, status=None, include_shadows=False):
        return [s for s in self.sessions.values() if s["user_id"] == user_id]


class FakePool:
    def __init__(self, kraken):
        self.kraken = kraken
        self.fail_with = None

    def client(self, user_id):
        if self.fail_with:
            raise self.fail_with
        return self.kraken.client()

    def public_client(self):
        return self.kraken.client(api_key=None, api_secret=None)


def setUpModule():
    order_limits.clear_cache()


class LiveTestCase(unittest.TestCase):
    def setUp(self):
        self._live_env = os.environ.get("LIVE_TRADING_ENABLED")
        os.environ["LIVE_TRADING_ENABLED"] = "true"
        self.repo = InMemoryLiveRepository()
        self.session = self.repo.add_session()
        self.kraken = FakeKraken()
        self.pool = FakePool(self.kraken)
        self.execution = LiveExecutionService(self.repo, currencies_fn=currencies)
        self.processor = ExecutionProcessor(self.repo)
        self.now = NOW + timedelta(seconds=1)
        self.quote = QUOTE
        self.manager = OrderManager(
            self.repo, self.pool, PairCatalog(self.pool.public_client()), self.processor,
            self.execution, lambda _instrument: self.quote, clock=lambda: self.now,
        )

    def tearDown(self):
        if self._live_env is None:
            os.environ.pop("LIVE_TRADING_ENABLED", None)
        else:
            os.environ["LIVE_TRADING_ENABLED"] = self._live_env

    def signal(self, signal="buy", quote=QUOTE):
        return self.execution.execute_signal(
            self.repo.get_session(1), instrument_id=BTC, signal=signal, reference_price=50000.0,
            candle_timestamp=NOW, quote=quote, signal_id=11, require_running=True,
        )

    def order(self, order_id=1):
        return self.repo.orders[order_id]

    def add_order_params(self, index=0):
        import urllib.parse
        return {k: v[0] for k, v in urllib.parse.parse_qs(self.kraken.calls("AddOrder")[index].content.decode()).items()}

    def execution_event(self, order, exec_type="filled", qty="0.002", price="50010.0", fee="0.4",
                        exec_id="TX-1", order_status_value="filled", **extra):
        return {
            "exec_type": exec_type, "order_status": order_status_value, "cl_ord_id": str(order["client_order_id"]),
            "order_id": "OABC-1", "exec_id": exec_id, "last_qty": qty, "last_price": price,
            "fees": [{"asset": "USD", "qty": fee}], "symbol": "BTC/USD", "side": order["side"],
            "timestamp": "2026-12-10T12:00:02.000Z", **extra,
        }


class SignalToOrderTests(LiveTestCase):
    def test_buy_signal_stores_one_pending_order_and_does_not_touch_cash(self):
        self.signal("buy")

        self.assertEqual(len(self.repo.orders), 1)
        order = self.order()
        self.assertEqual(order["status"], "pending")
        self.assertEqual(order["side"], "buy")
        uuid.UUID(order["client_order_id"])
        self.assertEqual(order["expected_price"], 50000.0)
        self.assertEqual(order["signal_id"], 11)
        self.assertAlmostEqual(order["quantity"], 100.0 / (50000.0 * 1.004), places=5)
        self.assertEqual(self.repo.sessions[1]["cash"], 100.0)
        self.assertEqual(self.repo.positions, {})

    def test_no_new_order_while_one_is_unfinished(self):
        self.signal("buy")
        self.signal("buy")
        self.assertEqual(len(self.repo.orders), 1)
        self.assertEqual(len(self.repo.events("candle_skipped")), 1)

    def test_no_order_without_fresh_quote(self):
        self.signal("buy", quote=None)
        self.assertEqual(self.repo.orders, {})
        self.assertIn("no fresh bid/ask", self.repo.events("candle_skipped")[0][2])

    def test_paused_session_places_no_order(self):
        self.repo.sessions[1]["status"] = "paused"
        self.signal("buy")
        self.assertEqual(self.repo.orders, {})

    def test_sell_signal_sells_the_whole_own_position(self):
        self.repo.upsert_position(session_id=1, instrument_id=BTC, quantity=0.0019, side="long",
                                  average_entry_price=50000.0, current_price=50000.0, realized_pnl=0.0,
                                  unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.38)
        self.repo.sessions[1]["cash"] = 4.6
        self.signal("sell")
        order = self.order()
        self.assertEqual(order["side"], "sell")
        self.assertAlmostEqual(order["quantity"], 0.0019)


class SendingTests(LiveTestCase):
    def setUp(self):
        super().setUp()
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"], "descr": {"order": "buy"}})
        self.signal("buy")

    def test_order_is_sent_once_with_its_own_id_and_deadline(self):
        self.manager.send_pending()
        self.manager.send_pending()

        self.assertEqual(len(self.kraken.calls("AddOrder")), 1)
        params = self.add_order_params()
        self.assertNotIn("validate", params)
        self.assertEqual(params["cl_ord_id"], self.order()["client_order_id"])
        self.assertEqual(params["oflags"], "fciq")
        self.assertEqual(params["pair"], "XBTUSD")
        self.assertEqual(len(params["volume"].split(".")[1]), 8)
        self.assertTrue(params["deadline"].endswith("Z"))
        self.assertEqual(self.order()["status"], "open")
        self.assertEqual(self.order()["exchange_order_id"], "OABC-1")

    def test_kraken_rejection(self):
        self.kraken.answers["AddOrder"] = {"error": ["EOrder:Invalid order"]}
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "rejected")
        self.assertIn("Invalid order", self.order()["status_reason"])
        self.assertEqual(self.repo.sessions[1]["status"], "running")

    def test_insufficient_funds_pauses_the_session(self):
        # The Risk Manager checked the balance, so the database and Kraken disagree (6.5.3).
        self.kraken.answers["AddOrder"] = {"error": ["EOrder:Insufficient funds"]}
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "rejected")
        self.assertEqual(self.repo.sessions[1]["status"], "paused")

    def test_timeout_makes_the_order_unknown_and_it_is_never_sent_again(self):
        self.kraken.answers["AddOrder"] = [httpx.ReadTimeout("timeout")]
        self.manager.send_pending()
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "unknown")
        self.assertEqual(len(self.kraken.calls("AddOrder")), 1)

    def test_service_unavailable_is_unknown_not_rejected(self):
        self.kraken.answers["AddOrder"] = {"error": ["EService:Unavailable"]}
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "unknown")

    def test_live_trading_switched_off_rejects_and_pauses(self):
        os.environ["LIVE_TRADING_ENABLED"] = "false"
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "rejected")
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertEqual(self.kraken.calls("AddOrder"), [])
        self.assertEqual(len(self.repo.events("auto_paused")), 1)

    def test_old_stored_order_is_not_sent(self):
        self.now = NOW + timedelta(seconds=20)
        self.manager.send_pending()
        self.assertEqual(self.order()["status"], "not_placed")
        self.assertEqual(self.kraken.calls("AddOrder"), [])


class LookupTests(LiveTestCase):
    def setUp(self):
        super().setUp()
        self.kraken.answers["AddOrder"] = {"error": ["EService:Unavailable"]}
        self.signal("buy")
        self.manager.send_pending()
        self.now = NOW + timedelta(seconds=40)

    def closed_with_trade(self, cl_ord_id):
        return ok({"closed": {"OABC-1": {
            "status": "closed", "cl_ord_id": cl_ord_id, "vol": "0.002", "vol_exec": "0.002",
            "trades": ["TX-1"],
        }}, "count": 1})

    def test_unknown_order_found_at_kraken_is_booked(self):
        self.kraken.answers["OpenOrders"] = ok({"open": {}})
        self.kraken.answers["ClosedOrders"] = self.closed_with_trade(self.order()["client_order_id"])
        self.kraken.answers["QueryTrades"] = ok({"TX-1": {"vol": "0.002", "price": "50010.0", "fee": "0.4",
                                                          "time": 1765368002.0, "ordertxid": "OABC-1"}})
        self.manager.check_orders()

        order = self.order()
        self.assertEqual(order["status"], "filled")
        self.assertEqual(order["exchange_order_id"], "OABC-1")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertAlmostEqual(self.repo.sessions[1]["cash"], 100.0 - 0.002 * 50010.0 - 0.4)

    def test_unknown_order_not_at_kraken_is_not_placed(self):
        self.kraken.answers["OpenOrders"] = ok({"open": {}})
        self.kraken.answers["ClosedOrders"] = ok({"closed": {}, "count": 0})
        self.manager.check_orders()
        self.assertEqual(self.order()["status"], "not_placed")
        self.assertEqual(self.repo.positions, {})

    def test_an_order_with_another_client_id_is_never_matched(self):
        self.kraken.answers["OpenOrders"] = ok({"open": {}})
        self.kraken.answers["ClosedOrders"] = self.closed_with_trade(str(uuid.uuid4()))
        self.manager.check_orders()
        self.assertEqual(self.order()["status"], "not_placed")
        self.assertEqual(self.kraken.calls("QueryTrades"), [])

    def test_not_looked_up_before_the_deadline(self):
        self.now = NOW + timedelta(seconds=10)
        self.manager.check_orders()
        self.assertEqual(self.kraken.calls("OpenOrders"), [])

    def test_session_paused_when_lookups_keep_failing(self):
        self.kraken.answers["OpenOrders"] = {"error": ["EAPI:Invalid key"]}
        for _ in range(3):
            self.manager.check_orders()
        self.assertEqual(self.order()["status"], "unknown")
        self.assertEqual(self.repo.sessions[1]["status"], "paused")
        self.assertIn("unclear", self.repo.sessions[1]["pause_reason"])

    def test_closed_order_is_not_finished_before_its_trades_are_booked(self):
        self.kraken.answers["OpenOrders"] = ok({"open": {}})
        closed = self.closed_with_trade(self.order()["client_order_id"])
        closed["result"]["closed"]["OABC-1"]["trades"] = []
        self.kraken.answers["ClosedOrders"] = closed
        self.manager.check_orders()
        self.assertNotEqual(self.order()["status"], "filled")
        self.assertEqual(self.order()["lookup_attempts"], 1)


class RestartTests(LiveTestCase):
    # A worker that stops at a bad moment; the restarted worker is a new
    # OrderManager on the same database.
    def restarted_manager(self):
        return OrderManager(
            self.repo, self.pool, PairCatalog(self.pool.public_client()), self.processor,
            self.execution, lambda _instrument: self.quote, clock=lambda: self.now,
        )

    def test_scenario_6_stopped_between_storing_and_sending(self):
        self.signal("buy")
        self.now = NOW + timedelta(seconds=60)
        self.restarted_manager().run_once()

        self.assertEqual(self.order()["status"], "not_placed")
        self.assertEqual(self.kraken.calls("AddOrder"), [])

    def test_scenario_7_stopped_right_after_sending(self):
        self.signal("buy")
        self.repo.mark_order_sent(1, self.now, self.now + timedelta(seconds=30))
        cl_ord_id = self.order()["client_order_id"]
        self.kraken.answers["OpenOrders"] = ok({"open": {}})
        self.kraken.answers["ClosedOrders"] = ok({"closed": {"OABC-1": {
            "status": "closed", "cl_ord_id": cl_ord_id, "vol": "0.002", "vol_exec": "0.002", "trades": ["TX-1"],
        }}, "count": 1})
        self.kraken.answers["QueryTrades"] = ok({"TX-1": {"vol": "0.002", "price": "50010.0", "fee": "0.4",
                                                          "time": 1765368002.0, "ordertxid": "OABC-1"}})
        self.now = NOW + timedelta(seconds=60)
        self.restarted_manager().run_once()

        self.assertEqual(self.order()["status"], "filled")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertEqual(self.kraken.calls("AddOrder"), [])


class ExecutionFeedTests(LiveTestCase):
    def setUp(self):
        super().setUp()
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})
        self.signal("buy")
        self.manager.send_pending()

    def test_partial_and_final_fill_are_booked(self):
        order = self.order()
        self.processor.handle_execution(USER, self.execution_event(
            order, exec_type="trade", qty="0.001", price="50000.0", fee="0.2", exec_id="TX-1",
            order_status_value="partially_filled"))
        self.assertEqual(self.order()["status"], "partially_filled")

        self.processor.handle_execution(USER, self.execution_event(
            order, qty="0.001", price="50020.0", fee="0.2", exec_id="TX-2"))

        order = self.order()
        self.assertEqual(order["status"], "filled")
        self.assertAlmostEqual(order["filled_quantity"], 0.002)
        self.assertAlmostEqual(order["fill_price"], 50010.0)
        self.assertAlmostEqual(order["fee"], 0.4)
        self.assertAlmostEqual(order["slippage"], (50010.0 - 50000.0) * 0.002)
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertAlmostEqual(self.repo.sessions[1]["cash"], 100.0 - 0.001 * 50000 - 0.001 * 50020 - 0.4)

    def _partial_then_canceled(self):
        order = self.order()
        self.processor.handle_execution(USER, self.execution_event(
            order, exec_type="trade", qty="0.001", price="50000.0", fee="0.2", exec_id="TX-1",
            order_status_value="partially_filled"))
        self.processor.handle_execution(USER, {
            "exec_type": "canceled", "order_status": "canceled", "cl_ord_id": str(order["client_order_id"]),
            "order_id": "OABC-1", "timestamp": "2026-12-10T12:00:03.000Z",
        })
        return order

    def test_scenario_2_partial_fill_is_topped_up_at_the_next_candle(self):
        order = self._partial_then_canceled()
        self.assertEqual(self.order()["status"], "canceled")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.001)

        self.signal("buy")
        top_up = self.order(2)
        self.assertEqual(top_up["side"], "buy")
        self.assertAlmostEqual(top_up["quantity"], order["quantity"] - 0.001)
        self.assertEqual(len(self.repo.orders), 2)

    def test_partial_fill_is_topped_up_only_once(self):
        self._partial_then_canceled()
        self.signal("buy")
        self.repo.orders[2]["status"] = "not_placed"
        self.signal("buy")
        self.assertEqual(len(self.repo.orders), 2)

    def test_filled_order_is_not_topped_up(self):
        self.processor.handle_execution(USER, self.execution_event(self.order()))
        self.signal("buy")
        self.assertEqual(len(self.repo.orders), 1)

    def test_partial_fill_is_not_topped_up_after_a_sell_signal(self):
        self._partial_then_canceled()
        self.signal("sell")
        sell = self.order(2)
        self.assertEqual(sell["side"], "sell")
        self.assertAlmostEqual(sell["quantity"], 0.001)

    def test_same_execution_twice_is_booked_once(self):
        event = self.execution_event(self.order())
        self.assertEqual(self.processor.handle_execution(USER, event), "booked")
        self.assertEqual(self.processor.handle_execution(USER, event), "updated")
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)

    def test_rest_booking_and_feed_share_the_execution_id(self):
        order = self.repo.find_order(order_id=1)
        self.processor.book_rest_trades("tx", order, {"TX-1": {"vol": "0.002", "price": "50010.0", "fee": "0.4", "time": 1.0}})
        self.processor.handle_execution(USER, self.execution_event(self.order()))
        self.assertAlmostEqual(self.repo.position_quantity(), 0.002)
        self.assertEqual(len(self.repo.fills), 1)

    def test_order_placed_by_the_user_on_kraken_is_ignored(self):
        event = self.execution_event(self.order(), cl_ord_id=None)
        event["order_id"] = "OTHER"
        self.assertEqual(self.processor.handle_execution(USER, event), "external")
        self.assertEqual(self.repo.fills, {})

    def test_execution_on_another_users_connection_is_ignored(self):
        self.assertEqual(self.processor.handle_execution(99, self.execution_event(self.order())), "ignored")
        self.assertEqual(self.repo.fills, {})

    def test_fee_in_base_currency_is_converted(self):
        event = self.execution_event(self.order(), fee="0.000008")
        event["fees"] = [{"asset": "BTC", "qty": "0.000008"}]
        self.processor.handle_execution(USER, event)
        self.assertAlmostEqual(self.order()["fee"], 0.000008 * 50010.0)

    def test_late_status_never_moves_an_order_back(self):
        self.processor.handle_execution(USER, self.execution_event(self.order()))
        self.processor.handle_execution(USER, {
            "exec_type": "new", "order_status": "new", "cl_ord_id": self.order()["client_order_id"], "order_id": "OABC-1",
        })
        self.assertEqual(self.order()["status"], "filled")

    def test_selling_closes_the_position_with_a_trade(self):
        self.processor.handle_execution(USER, self.execution_event(self.order()))
        self.signal("sell")
        sell = self.order(2)
        self.manager.send_pending()
        self.processor.handle_execution(USER, self.execution_event(
            sell, price="51000.0", fee="0.408", exec_id="TX-9"))

        self.assertAlmostEqual(self.repo.position_quantity(), 0.0)
        self.assertEqual(len(self.repo.trades), 1)
        trade = self.repo.trades[0]
        self.assertAlmostEqual(trade["gross_pnl"], (51000.0 - 50010.0) * 0.002)
        self.assertAlmostEqual(trade["net_pnl"], (51000.0 - 50010.0) * 0.002 - 0.4 - 0.408)


class StoppingTests(LiveTestCase):
    def test_stop_without_position_stops_at_once(self):
        self.repo.sessions[1]["status"] = "stopping"
        self.manager.progress_stopping()
        self.assertEqual(self.repo.sessions[1]["status"], "stopped")

    def test_stop_sells_the_own_position_then_stops(self):
        self.kraken.answers["AddOrder"] = ok({"txid": ["OABC-1"]})
        self.signal("buy")
        self.manager.send_pending()
        self.processor.handle_execution(USER, self.execution_event(self.order()))

        self.repo.sessions[1]["status"] = "stopping"
        self.manager.progress_stopping()
        sell = self.order(2)
        self.assertEqual((sell["side"], sell["signal"]), ("sell", "exit_manual"))
        self.assertAlmostEqual(sell["quantity"], 0.002)
        self.assertEqual(self.repo.sessions[1]["status"], "stopping")

        self.manager.send_pending()
        self.processor.handle_execution(USER, self.execution_event(sell, exec_id="TX-2"))
        self.manager.progress_stopping()
        self.assertEqual(self.repo.sessions[1]["status"], "stopped")

    def test_stop_waits_for_a_fresh_quote(self):
        self.repo.upsert_position(session_id=1, instrument_id=BTC, quantity=0.002, side="long",
                                  average_entry_price=50000.0, current_price=50000.0, realized_pnl=0.0,
                                  unrealized_pnl=0.0, entry_timestamp=NOW, entry_fees=0.4)
        self.repo.sessions[1]["status"] = "stopping"
        self.quote = None
        self.manager.progress_stopping()
        self.assertEqual(self.repo.orders, {})
        self.assertEqual(self.repo.sessions[1]["status"], "stopping")


class ListenerTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        class Processor:
            def handle_execution(inner, user_id, event):
                self.calls.append((user_id, event["exec_id"]))

        self.listener = ExecutionsListener(None, None, Processor(), url="wss://test")

    def test_execution_messages_are_handed_on(self):
        message = {"channel": "executions", "type": "update", "data": [{"exec_id": "A"}, {"exec_id": "B"}]}
        self.assertTrue(asyncio.run(self.listener.dispatch(7, json.dumps(message))))
        self.assertEqual(self.calls, [(7, "A"), (7, "B")])

    def test_refused_subscription_raises_so_the_connection_is_rebuilt(self):
        message = {"method": "subscribe", "success": False, "error": "EGeneral:Invalid token"}
        with self.assertRaises(RuntimeError):
            asyncio.run(self.listener.dispatch(7, json.dumps(message)))

    def test_subscription_asks_for_snapshots_explicitly(self):
        params = subscribe_message("tok")["params"]
        self.assertEqual((params["channel"], params["snap_orders"], params["snap_trades"]), ("executions", True, True))


class StartSessionTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryLiveRepository()

        class Strategies:
            def get_strategy_by_id(inner, strategy_id):
                return {"id": strategy_id, "user_id": USER, "principle": "rule_based", "crypto1": BTC,
                        "crypto2": None, "timeframe": "1h",
                        "parameters": {"tokens": [{"type": "price"}, {"type": "operator", "value": ">"},
                                                  {"type": "number", "value": 1}]}}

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

    def start(self, **overrides):
        args = {"user_id": USER, "strategy_id": 3, "amount": 100, "taker_fee_pct": 0.4,
                "confirm_real_money": True, "acknowledge_few_paper_trades": False}
        args.update(overrides)
        return self.service.create_live_session(**args)

    def refused_code(self, **overrides):
        with self.assertRaises(LiveSessionRefused) as raised:
            self.start(**overrides)
        return raised.exception.code

    def test_session_uses_amount_and_real_fee(self):
        session = self.start()
        self.assertEqual(session["settings"]["initialCapital"], 100.0)
        self.assertEqual(session["settings"]["takerFee"], 0.4)
        self.assertIn("Mandate", self.repo.events("started")[0][2])

    def test_real_money_must_be_confirmed(self):
        self.assertEqual(self.refused_code(confirm_real_money=False), "confirmation_required")

    def test_amount_must_be_above_zero(self):
        self.assertEqual(self.refused_code(amount=0), "amount_limit")

    def test_amount_above_the_former_poc_limit_is_accepted(self):
        # No system maximum outside the Proof of Concept (6.5.2).
        self.assertEqual(self.start(amount=5000)["settings"]["initialCapital"], 5000.0)

    def test_few_paper_trades_needs_explicit_acknowledgement(self):
        self.repo.paper_round_trips = 4
        self.assertEqual(self.refused_code(), "few_paper_trades")
        session = self.start(acknowledge_few_paper_trades=True)
        self.assertTrue(session["settings"]["acknowledgedFewPaperTrades"])

    def test_one_live_session_per_pair(self):
        self.start()
        self.assertEqual(self.refused_code(), "pair_in_use")

    def test_no_maximum_amount_per_user(self):
        self.repo.add_session(instrument_id=2, initial_capital=450.0)
        self.assertEqual(self.start(amount=100)["settings"]["initialCapital"], 100.0)


class StatusTests(unittest.TestCase):
    def test_status_only_moves_forward(self):
        self.assertTrue(order_status.may_move("pending", "open"))
        self.assertTrue(order_status.may_move("unknown", "not_placed"))
        self.assertFalse(order_status.may_move("partially_filled", "open"))
        self.assertFalse(order_status.may_move("filled", "canceled"))

    def test_kraken_statuses(self):
        self.assertEqual(order_status.from_kraken("closed"), "filled")
        self.assertEqual(order_status.from_kraken("open", 0.5), "partially_filled")
        self.assertEqual(order_status.from_kraken("pending_new"), "open")
        self.assertIsNone(order_status.from_kraken("amended"))


if __name__ == "__main__":
    unittest.main()
