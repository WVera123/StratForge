# Reconciliation Service (research document 6.4.4): compares the database with
# Kraken for one user. Kraken is leading (ATN-04): its state is always taken
# over. A difference that an own order explains is taken over and logged; one
# that can not be explained pauses the session. After a restart of the worker
# every session with a difference is paused (RISK-12).
import logging
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from modules.live_trading.kraken.errors import KrakenError, KrakenTransportError
from modules.live_trading.kraken.pool import NoLinkedAccount
from modules.live_trading.live import status as order_status
from modules.live_trading.live.processing import apply_status, auto_pause

logger = logging.getLogger(__name__)

TRIGGERS = ("startup", "reconnect", "order", "periodic", "resume", "manual")
PERIODIC_SECONDS = 300
# ClosedOrders is read from the previous run, with a margin for clock skew.
START_MARGIN = timedelta(minutes=1)
MAX_PAGES = 20
PAGE_SIZE = 50
# A sent order is only compared after its deadline plus this margin; before
# that it may still be on its way (6.4.3).
IN_FLIGHT_MARGIN = timedelta(seconds=5)
EPSILON = 1e-12

SESSION_STATUSES = ("running", "paused", "stopping", "emergency_stopped")


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True


def _difference(kind: str, explained: bool, detail: str, session_id: int | None = None, **extra) -> dict:
    return {"kind": kind, "explained": explained, "detail": detail, "session_id": session_id, **extra}


def short_volume(open_positions, pair) -> float:
    # Volume of the open spot margin shorts on this pair (OpenPositions,
    # research document 6.2.2): opened minus already closed. Kraken returns a
    # dict per position, or a list when the positions are consolidated.
    items = open_positions.values() if isinstance(open_positions, dict) else (open_positions or [])
    total = 0.0
    for item in items:
        if item.get("type") != "sell" or not pair.matches(item.get("pair")):
            continue
        if item.get("posstatus", "open") != "open":
            continue
        total += float(item.get("vol") or 0) - float(item.get("vol_closed") or 0)
    return total


class ReconciliationService:
    def __init__(self, repository, pool, catalog, processor, lookup_fn,
                 clock=lambda: datetime.now(timezone.utc), monotonic=time.monotonic):
        self.repository = repository
        self.pool = pool
        self.catalog = catalog
        self.processor = processor
        # OrderManager._lookup: the same lookup as after a deadline (check 1).
        self.lookup_fn = lookup_fn
        self.clock = clock
        self.monotonic = monotonic
        self._requests: dict[int, str] = {}
        self._lock = threading.Lock()
        self._last_periodic = monotonic()
        self._last_order_check = clock()

    # ---------------------------------------------------------------- triggers
    def request(self, user_id: int, trigger: str) -> None:
        # From the listener after a reconnect; the loop runs it.
        with self._lock:
            self._requests.setdefault(int(user_id), trigger)

    def run_once(self) -> None:
        with self._lock:
            due, self._requests = dict(self._requests), {}

        now = self.clock()
        # After every finished order (6.4.4).
        for user_id in self.repository.users_with_finished_orders(self._last_order_check):
            due.setdefault(int(user_id), "order")
        self._last_order_check = now

        if self.monotonic() - self._last_periodic >= PERIODIC_SECONDS:
            self._last_periodic = self.monotonic()
            for user_id in self.repository.users_with_live_activity():
                due.setdefault(int(user_id), "periodic")

        for user_id, trigger in due.items():
            try:
                self.reconcile(user_id, trigger)
            except Exception:
                logger.exception("Reconciliation of user %s failed", user_id)

    # ------------------------------------------------------------------- a run
    def reconcile(self, user_id: int, trigger: str) -> dict:
        run_id = self.repository.start_reconciliation(user_id, trigger)
        differences: list[dict] = []
        external = 0
        error = None
        try:
            client = self.pool.client(user_id)
        except NoLinkedAccount as exc:
            client, error = None, str(exc)

        if client is not None:
            try:
                differences += self._order_statuses(user_id)
                found, external = self._executions(client, user_id)
                differences += found
                differences += self._balances(client, user_id)
            except (KrakenError, KrakenTransportError, NoLinkedAccount) as exc:
                error = str(exc)
            finally:
                client.close()

        status = "failed" if error else ("differences" if differences else "ok")
        self._act(user_id, trigger, differences)
        self.repository.finish_reconciliation(run_id, status, differences, external, error)
        if differences or error:
            logger.warning("Reconciliation %s of user %s (%s): %s %s", run_id, user_id, trigger, status,
                           error or differences)
        return {"run_id": run_id, "trigger": trigger, "status": status, "differences": differences,
                "external_orders": external, "error": error}

    def _order_statuses(self, user_id: int) -> list[dict]:
        # Check 1: every own order that is not finished has the same status at Kraken.
        differences = []
        now = self.clock()
        for order in self.repository.sent_unfinished_orders(user_id):
            if order["status"] in (order_status.PENDING, order_status.UNKNOWN) and order.get("deadline") \
                    and order["deadline"] + IN_FLIGHT_MARGIN > now:
                continue
            before = (order["status"], float(order.get("filled_quantity") or 0))
            self.lookup_fn(order)
            after_order = self.repository.find_order(order_id=int(order["id"]))
            after = (after_order["status"], float(after_order.get("filled_quantity") or 0))
            if after != before:
                differences.append(_difference(
                    "order_status", True,
                    f"order {order['client_order_id']}: {before[0]} -> {after[0]} (Kraken's state taken over)",
                    session_id=int(order["session_id"]), order_id=int(order["id"]),
                ))
        return differences

    def _executions(self, client, user_id: int) -> tuple[list[dict], int]:
        # Checks 2 and 4: Kraken's executed volume of every closed order equals
        # the booked fills; closed orders without an own id are external.
        start = self.repository.last_reconciliation_start(user_id) or self.repository.first_live_session_start(user_id)
        if start is None:
            return [], 0
        since = int((start - START_MARGIN).timestamp())

        differences, external = [], 0
        for page in range(MAX_PAGES):
            result = client.closed_orders_since(since, page * PAGE_SIZE)
            closed = result.get("closed") or {}
            for txid, info in closed.items():
                difference, is_external = self._compare_closed(client, user_id, txid, info)
                external += is_external
                if difference:
                    differences.append(difference)
            if (page + 1) * PAGE_SIZE >= int(result.get("count") or 0) or not closed:
                break
        return differences, external

    def _compare_closed(self, client, user_id: int, txid: str, info: dict) -> tuple[dict | None, int]:
        client_order_id = info.get("cl_ord_id")
        order = self.repository.find_order(client_order_id=client_order_id) if client_order_id else None
        if order is None or int(order["user_id"]) != int(user_id):
            if client_order_id and _is_uuid(client_order_id):
                # Looks like an order of the worker, but StratForge never stored
                # it: what leaves the system no longer matches what went in
                # (Knight Capital, 6.5.10). Every live session of the user pauses.
                return _difference(
                    "unknown_own_order", False,
                    f"Kraken order {txid} has a StratForge-style id ({client_order_id}) that StratForge did not store",
                    user_wide=True,
                ), 0
            # The user trades on the account (6.4.5): logged, no pause on its own.
            return None, 1 if float(info.get("vol_exec") or 0) > 0 else 0

        vol_exec = float(info.get("vol_exec") or 0)
        booked = float(order.get("filled_quantity") or 0)
        if vol_exec <= booked + EPSILON:
            return None, 0

        # A fill was missed, e.g. during an outage: book Kraken's trades.
        was_unfinished = not order_status.is_finished(order["status"])
        trades = client.query_trades(list(info["trades"])) if info.get("trades") else {}
        with self.repository.transaction() as tx:
            current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
            if txid and not current.get("exchange_order_id"):
                self.repository.update_order(int(current["id"]), conn=tx, exchange_order_id=txid)
                current["exchange_order_id"] = txid
            self.processor.book_rest_trades(tx, current, trades)
            new_status = order_status.from_kraken(info.get("status"), vol_exec)
            if new_status:
                apply_status(self.repository, tx, current, new_status, reason=info.get("reason"))
            now_booked = float(current.get("filled_quantity") or 0)

        complete = now_booked + EPSILON >= vol_exec
        # Explained when the order was still open and all its trades are now
        # booked. An order StratForge saw as finished (not placed, rejected)
        # that Kraken executed can not be explained.
        return _difference(
            "missed_execution", was_unfinished and complete,
            f"order {order['client_order_id']}: Kraken executed {vol_exec}, booked {booked} -> {now_booked}",
            session_id=int(order["session_id"]), order_id=int(order["id"]),
        ), 0

    def _balances(self, client, user_id: int) -> list[dict]:
        # Check 3: the balance per coin covers the long positions of all live
        # sessions, and Kraken's open margin positions cover their shorts.
        held: dict[str, list[tuple[dict, dict, object]]] = {}
        shorts: dict[str, list[tuple[dict, dict, object]]] = {}
        for session in self.repository.list_live_sessions(SESSION_STATUSES, user_id=user_id):
            for position in self.repository.get_positions(int(session["id"])):
                quantity = float(position.get("quantity") or 0)
                if abs(quantity) <= EPSILON:
                    continue
                pair = self.catalog.get(self.repository.instrument_symbol(int(position["instrument_id"])))
                if quantity > 0:
                    held.setdefault(pair.base_asset, []).append((session, position, pair))
                else:
                    shorts.setdefault(pair.symbol, []).append((session, position, pair))

        differences = []
        if held:
            balances = client.balance_ex()
            for asset, items in held.items():
                have = float((balances.get(asset) or {}).get("balance") or 0)
                differences += self._compare(asset, have, items, "balance_shortfall", "Kraken holds")
        if shorts:
            positions = client.open_positions()
            for symbol, items in shorts.items():
                pair = items[0][2]
                have = short_volume(positions, pair)
                differences += self._compare(symbol, have, items, "short_shortfall", "Kraken's open short is")
        return differences

    def _compare(self, label: str, have: float, items: list, kind: str, wording: str) -> list[dict]:
        # More at Kraken is fine: StratForge only trades what the session
        # bought or sold short itself (6.4.5). Less is taken over from Kraken.
        total = sum(abs(float(position["quantity"])) for _, position, _ in items)
        tolerance = 10 ** -min(pair.lot_decimals for _, _, pair in items)
        if have + tolerance >= total:
            return []

        if len(items) == 1:
            session, position, _ = items[0]
            sign = 1 if float(position["quantity"]) > 0 else -1
            with self.repository.transaction() as tx:
                self.repository.set_position_quantity(int(session["id"]), int(position["instrument_id"]),
                                                      sign * max(have, 0.0), conn=tx)
            return [_difference(
                kind, False,
                f"{label}: {wording} {have:.8f}, the session's position was {total:.8f}; "
                "position lowered to Kraken's state",
                session_id=int(session["id"]), asset=label,
            )]
        # Several sessions hold this coin: the shortfall can not be assigned (AT-15).
        return [_difference(
            kind, False, f"{label}: {wording} {have:.8f}, the live sessions together {total:.8f}",
            session_id=int(session["id"]), asset=label,
        ) for session, _, _ in items]

    # --------------------------------------------------------------- outcome
    def _act(self, user_id: int, trigger: str, differences: list[dict]) -> None:
        by_session: dict[int, list[dict]] = {}
        for difference in differences:
            if difference.get("session_id") is not None:
                by_session.setdefault(int(difference["session_id"]), []).append(difference)
        user_wide = [difference for difference in differences if difference.get("user_wide")]
        if user_wide:
            for session in self.repository.list_live_sessions(SESSION_STATUSES, user_id=user_id):
                by_session.setdefault(int(session["id"]), []).extend(user_wide)
        if not by_session:
            return

        serious = {}
        with self.repository.transaction() as tx:
            for session_id, items in by_session.items():
                text = "; ".join(d["detail"] for d in items)
                self.repository.add_activity(session_id, "reconciliation", f"Reconciliation ({trigger}): {text}.",
                                             conn=tx)
                # After a restart every difference pauses (RISK-12); otherwise
                # only one that an own order can not explain.
                if trigger == "startup" or any(not d["explained"] for d in items):
                    auto_pause(self.repository, session_id, f"difference with Kraken ({text})", tx, notify=False)
                    serious[session_id] = text
            # An explained difference is only logged; one that pauses asks for
            # action (6.5.6).
            if serious:
                self.repository.add_notification(
                    user_id, "reconciliation", "Difference between StratForge and Kraken",
                    "; ".join(f"session #{sid}: {text}" for sid, text in serious.items())
                    + ". Kraken's state was taken over and the session was paused.",
                    action_required=True, conn=tx,
                )
