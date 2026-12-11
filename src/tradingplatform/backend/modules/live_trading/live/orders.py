import logging
import time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal

from modules.live_trading.kraken.errors import (
    KIND_KEY, KIND_RATE_LIMIT, KIND_REJECTED, KIND_UNKNOWN, KrakenError, KrakenTransportError, LiveTradingDisabledError,
)
from modules.live_trading.kraken.pool import NoLinkedAccount
from modules.live_trading.live import status as order_status
from modules.live_trading.live.processing import apply_status, auto_pause
from modules.live_trading.live.risk import EMERGENCY_EXIT_SIGNAL, RISK_REASON_PREFIX, RiskManager

logger = logging.getLogger(__name__)

# Kraken accepts a deadline between 2 and 60 seconds ahead (6.4.3).
DEADLINE_SECONDS = 30
# Extra wait after the deadline before an unknown order is looked up.
LOOKUP_MARGIN_SECONDS = 5
# A stored order that was not sent within this time is dropped: its signal is old.
SEND_MAX_AGE_SECONDS = 15
# An open order without news for this long is checked over REST.
STALE_ORDER_SECONDS = 60
# Pause the session when the status of an order can not be determined (6.5.3).
MAX_LOOKUP_ATTEMPTS = 3
# Wait between two attempts to sell the position of a stopping session (6.5.4).
EXIT_RETRY_SECONDS = 60
# Wait between two cancel requests for the same order at an emergency stop.
CANCEL_RETRY_SECONDS = 10
# Pause after this many orders in a row were refused or not placed (6.5.3).
MAX_FAILED_ORDERS = 3
INSUFFICIENT_FUNDS = "EOrder:Insufficient funds"


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _volume(quantity, lot_decimals: int) -> Decimal:
    step = Decimal(1).scaleb(-lot_decimals)
    return Decimal(str(abs(float(quantity)))).quantize(step, rounding=ROUND_DOWN)


def _open_positions(positions: list[dict]) -> list[dict]:
    # Long (quantity > 0) and short (quantity < 0) positions of a session.
    return [p for p in positions if abs(float(p.get("quantity") or 0)) > 1e-12]


class OrderManager:
    # Runs in the worker. Sends orders after they were stored (ATN-11), never
    # sends an order again, and resolves every order to a final status (6.4.3).
    def __init__(self, repository, pool, catalog, processor, execution_service, quote_fn,
                 clock=lambda: datetime.now(timezone.utc), monotonic=time.monotonic, risk=None):
        self.repository = repository
        self.pool = pool
        self.catalog = catalog
        self.processor = processor
        self.execution_service = execution_service
        self.quote_fn = quote_fn
        self.clock = clock
        self.monotonic = monotonic
        self.risk = risk or RiskManager(repository, clock=clock, monotonic=monotonic)
        self._last_exit_attempt: dict[int, float] = {}
        self._last_cancel: dict[int, float] = {}

    def run_once(self) -> None:
        for step in (self.send_pending, self.check_orders, self.progress_stopping, self.progress_emergency):
            try:
                step()
            except Exception:
                logger.exception("Order manager step %s failed", step.__name__)

    # ------------------------------------------------------------- sending
    def send_pending(self) -> None:
        for order in self.repository.orders_to_send():
            if self.clock() - order["created_at"] > timedelta(seconds=SEND_MAX_AGE_SECONDS):
                self._finish(order, order_status.NOT_PLACED, "not sent in time; the signal is too old")
                continue
            self._send(order)

    def _send(self, order: dict) -> None:
        try:
            client = self.pool.client(int(order["user_id"]))
        except NoLinkedAccount:
            self._finish(order, order_status.REJECTED, "no Kraken account linked", pause=True)
            return

        sent = False
        try:
            pair = self.catalog.get(self.repository.instrument_symbol(int(order["instrument_id"])))
            volume = _volume(order["quantity"], pair.lot_decimals)
            session = self.repository.get_session(int(order["session_id"]))
            refusal = self.risk.check(order, session, client, pair, volume, self.quote_fn(int(order["instrument_id"])))
            if refusal:
                self._refuse(order, refusal)
                return

            # Committed before the request: after a crash the order is looked
            # up instead of sent again (6.4.3).
            now = self.clock()
            deadline = now + timedelta(seconds=DEADLINE_SECONDS)
            if not self.repository.mark_order_sent(int(order["id"]), now, deadline):
                return
            sent = True
            result = client.add_order(
                pair.altname, order["side"], str(volume), str(order["client_order_id"]),
                validate=False, deadline=_iso(deadline),
                leverage=order.get("leverage"), reduce_only=bool(order.get("reduce_only")),
            )
        except LiveTradingDisabledError as error:
            self._finish(order, order_status.REJECTED, str(error), pause=True)
        except KrakenError as error:
            self._kraken_error(order, error, sent)
        except KrakenTransportError as error:
            if sent:
                self._finish(order, order_status.UNKNOWN, f"no answer from Kraken ({error})")
            else:
                self._finish(order, order_status.NOT_PLACED, f"Kraken could not be reached ({error})")
        except ValueError as error:
            self._finish(order, order_status.REJECTED, str(error))
        else:
            txid = (result.get("txid") or [None])[0]
            with self.repository.transaction() as tx:
                current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
                if txid and not current.get("exchange_order_id"):
                    self.repository.update_order(int(order["id"]), conn=tx, exchange_order_id=txid)
                    current["exchange_order_id"] = txid
                apply_status(self.repository, tx, current, order_status.OPEN)
        finally:
            client.close()

    def _kraken_error(self, order: dict, error: KrakenError, sent: bool) -> None:
        # What happens after a Kraken error (6.5.3).
        reason = ", ".join(error.codes)
        if error.kind == KIND_KEY:
            # Key or permission problem: every live session of the user pauses.
            self._finish(order, order_status.REJECTED if sent else order_status.NOT_PLACED, reason,
                         pause_user=True)
        elif not sent:
            # A query before sending failed: the order never left StratForge.
            self._finish(order, order_status.NOT_PLACED, reason)
        elif error.kind == KIND_REJECTED:
            # Insufficient funds: the Risk Manager already checked the balance,
            # so the database and Kraken disagree. Reconciliation follows in 4d.
            self._finish(order, order_status.REJECTED, reason, pause=error.has(INSUFFICIENT_FUNDS))
        else:
            # Unavailable, deadline elapsed, internal error, nonce, rate limit,
            # unknown code: the order may have been placed. Never sent again.
            pause = error.kind in (KIND_RATE_LIMIT, KIND_UNKNOWN)
            self._finish(order, order_status.UNKNOWN, reason, pause=pause)

    def _refuse(self, order: dict, refusal) -> None:
        # Refused by the Risk Manager: never sent, logged with the reason (6.5.2).
        with self.repository.transaction() as tx:
            current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
            apply_status(self.repository, tx, current, order_status.NOT_PLACED,
                         reason=refusal.status_reason, activity="order_rejected_risk")
            if refusal.pause:
                auto_pause(self.repository, int(order["session_id"]), refusal.status_reason, tx)
            else:
                # In the app only (6.5.6).
                self.repository.add_notification(
                    int(current["user_id"]), "order_rejected_risk", "Order not placed",
                    f"Session #{order['session_id']}: {refusal.status_reason}.",
                    session_id=int(order["session_id"]), conn=tx,
                )

    def _finish(self, order: dict, status: str, reason: str, pause: bool = False, pause_user: bool = False) -> None:
        with self.repository.transaction() as tx:
            current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
            apply_status(self.repository, tx, current, status, reason=reason)
            session_id = int(order["session_id"])
            if pause_user:
                for session in self.repository.list_live_sessions(("running",), user_id=int(current["user_id"])):
                    auto_pause(self.repository, int(session["id"]), f"problem with the Kraken key ({reason})", tx)
            elif pause:
                auto_pause(self.repository, session_id, reason, tx)
            elif status in (order_status.REJECTED, order_status.NOT_PLACED):
                self._pause_after_failures(session_id, tx)

    def _pause_after_failures(self, session_id: int, tx) -> None:
        # Three orders in a row refused by Kraken or not placed (6.5.3).
        # Orders refused by the Risk Manager do not count: those pause on their own.
        last = self.repository.last_finished_orders(session_id, MAX_FAILED_ORDERS, conn=tx)
        if len(last) == MAX_FAILED_ORDERS and all(
            o["status"] in (order_status.REJECTED, order_status.NOT_PLACED)
            and not str(o.get("status_reason") or "").startswith(RISK_REASON_PREFIX)
            for o in last
        ):
            auto_pause(self.repository, session_id, f"{MAX_FAILED_ORDERS} orders in a row were refused or not placed", tx)

    def _pause(self, session_id: int, reason: str, tx) -> None:
        auto_pause(self.repository, session_id, reason, tx)

    # ------------------------------------------------------------- lookups
    def check_orders(self) -> None:
        now = self.clock()
        orders = self.repository.orders_to_check(
            deadline_before=now - timedelta(seconds=LOOKUP_MARGIN_SECONDS),
            stale_before=now - timedelta(seconds=STALE_ORDER_SECONDS),
        )
        for order in orders:
            try:
                self._lookup(order)
            except (KrakenError, KrakenTransportError, NoLinkedAccount) as error:
                self._lookup_failed(order, str(error))

    def _lookup(self, order: dict) -> None:
        client = self.pool.client(int(order["user_id"]))
        try:
            txid, info = self._find_at_kraken(client, order)
            trades = {}
            if info and info.get("trades"):
                trades = client.query_trades(list(info["trades"]))
        finally:
            client.close()

        with self.repository.transaction() as tx:
            current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
            if order_status.is_finished(current["status"]):
                return

            if info is None:
                if current["status"] in (order_status.PENDING, order_status.UNKNOWN):
                    # Not at Kraken after the deadline: it will never be
                    # executed. The next candle decides again (6.4.3).
                    apply_status(self.repository, tx, current, order_status.NOT_PLACED,
                                 reason="not found at Kraken after the deadline")
                    self._pause_after_failures(int(current["session_id"]), tx)
                else:
                    self._count_attempt(current, "order not found by its Kraken id", tx)
                return

            if txid and not current.get("exchange_order_id"):
                self.repository.update_order(int(current["id"]), conn=tx, exchange_order_id=txid)
                current["exchange_order_id"] = txid

            self.processor.book_rest_trades(tx, current, trades)

            vol_exec = float(info.get("vol_exec") or 0)
            new_status = order_status.from_kraken(info.get("status"), vol_exec)
            booked = float(current.get("filled_quantity") or 0)
            if new_status and order_status.is_finished(new_status) and booked + 1e-12 < vol_exec:
                # Kraken executed more than the trades we could book: wait for
                # the trades instead of closing the order with a wrong position.
                self._count_attempt(current, f"booked {booked} of {vol_exec} executed", tx)
                return

            if new_status:
                apply_status(self.repository, tx, current, new_status, reason=info.get("reason"))
            self.repository.update_order(int(current["id"]), conn=tx, lookup_attempts=0)

    @staticmethod
    def _find_at_kraken(client, order: dict) -> tuple[str | None, dict | None]:
        if order.get("exchange_order_id"):
            txid = order["exchange_order_id"]
            return txid, client.query_orders(txid).get(txid)

        # Matched on cl_ord_id here as well, so a filter that Kraken ignores
        # can never attach another order.
        wanted = str(order["client_order_id"])
        for result, key in ((client.open_orders(wanted), "open"), (client.closed_orders(wanted), "closed")):
            for txid, info in (result.get(key) or {}).items():
                if str(info.get("cl_ord_id")) == wanted:
                    return txid, info
        return None, None

    def _lookup_failed(self, order: dict, reason: str) -> None:
        with self.repository.transaction() as tx:
            current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
            self._count_attempt(current, reason, tx)

    def _count_attempt(self, order: dict, reason: str, tx) -> None:
        attempts = int(order.get("lookup_attempts") or 0) + 1
        self.repository.update_order(int(order["id"]), conn=tx, lookup_attempts=attempts)
        if attempts == MAX_LOOKUP_ATTEMPTS:
            self._pause(int(order["session_id"]), f"status of order {order['client_order_id']} unclear ({reason})", tx)

    # ------------------------------------------------------------- stopping
    def progress_stopping(self) -> None:
        for session in self.repository.list_live_sessions(("stopping",)):
            try:
                self._progress_stop(session)
            except Exception:
                logger.exception("Stopping live session %s failed", session["id"])

    def _progress_stop(self, session: dict) -> None:
        session_id = int(session["id"])
        with self.repository.transaction() as tx:
            locked = self.repository.get_session(session_id, conn=tx, for_update=True)
            if locked is None or locked["status"] != "stopping":
                return
            if self.repository.get_unfinished_orders(session_id, conn=tx):
                return

            open_positions = _open_positions(self.repository.get_positions(session_id, conn=tx))
            if not open_positions:
                self.repository.set_live_status(session_id, "stopped", conn=tx)
                self.repository.add_activity(session_id, "stopped", "Live trading engine stopped; no open position.", conn=tx)
                self._last_exit_attempt.pop(session_id, None)
                return

            self._sell_positions(locked, open_positions, "exit_manual", tx)

    def _sell_positions(self, session: dict, positions: list[dict], signal: str, tx) -> None:
        # Close the session's own positions with one market order each, at
        # most once a minute: a long is sold, a short is bought back (6.2.2).
        session_id = int(session["id"])
        last = self._last_exit_attempt.get(session_id)
        if last is not None and self.monotonic() - last < EXIT_RETRY_SECONDS:
            return
        self._last_exit_attempt[session_id] = self.monotonic()

        for position in positions:
            instrument_id = int(position["instrument_id"])
            quantity = float(position["quantity"])
            quote = self.quote_fn(instrument_id)
            price = (quote.bid if quantity > 0 else quote.ask) if quote is not None else None
            if not price:
                self.repository.add_activity(
                    session_id, "candle_skipped",
                    "Closing the open position postponed: no fresh bid/ask from Kraken. Retried in a minute.",
                    conn=tx,
                )
                continue
            self.execution_service.create_exit_order(
                session, tx, instrument_id=instrument_id, quantity=quantity,
                reference_price=float(price), candle_timestamp=self.clock(), quote=quote, signal=signal,
            )

    # ------------------------------------------------------- emergency stop
    def progress_emergency(self) -> None:
        # The API only sets the flag; the worker acts on it within seconds (6.5.4).
        for session in self.repository.list_live_sessions(("emergency_stopped",)):
            try:
                self._progress_emergency(session)
            except Exception:
                logger.exception("Emergency stop of live session %s failed", session["id"])

    def _progress_emergency(self, session: dict) -> None:
        session_id = int(session["id"])
        emergency = self.repository.get_emergency(int(session["user_id"]))
        level = int(emergency["level"]) if emergency else 1

        to_cancel = []
        with self.repository.transaction() as tx:
            unfinished = self.repository.get_unfinished_orders(session_id, conn=tx)
            for order in unfinished:
                if order.get("signal") == EMERGENCY_EXIT_SIGNAL:
                    continue
                if order["status"] == order_status.PENDING and order.get("sent_at") is None:
                    current = self.repository.find_order(order_id=int(order["id"]), conn=tx, for_update=True)
                    apply_status(self.repository, tx, current, order_status.NOT_PLACED, reason="emergency stop")
                elif order["status"] in (order_status.OPEN, order_status.PARTIALLY_FILLED):
                    to_cancel.append(order)

        # Only the own orders, by cl_ord_id; never CancelAll, which would also
        # cancel the orders the user placed on Kraken (6.5.4).
        for order in to_cancel:
            self._cancel(session, order)

        if level == 2 and not unfinished:
            with self.repository.transaction() as tx:
                locked = self.repository.get_session(session_id, conn=tx, for_update=True)
                if locked is None or locked["status"] != "emergency_stopped":
                    return
                open_positions = _open_positions(self.repository.get_positions(session_id, conn=tx))
                if open_positions:
                    self._sell_positions(locked, open_positions, EMERGENCY_EXIT_SIGNAL, tx)

    def _cancel(self, session: dict, order: dict) -> None:
        last = self._last_cancel.get(int(order["id"]))
        if last is not None and self.monotonic() - last < CANCEL_RETRY_SECONDS:
            return
        self._last_cancel[int(order["id"])] = self.monotonic()

        client = self.pool.client(int(session["user_id"]))
        try:
            client.cancel_order(str(order["client_order_id"]))
            message = f"Emergency stop: cancel requested for order {order['client_order_id']}."
        except (KrakenError, KrakenTransportError) as error:
            # Often the order was filled in the meantime; the lookup and the
            # executions feed settle its final status.
            message = f"Emergency stop: cancel of order {order['client_order_id']} failed ({error})."
        finally:
            client.close()
        self.repository.add_activity(int(session["id"]), "emergency_stop", message)
