import uuid
from datetime import datetime

from modules.execution.fill_model import make_fill
from modules.execution.signals import signal_to_target
from modules.execution.venue import OrderRequest
from modules.trading.services.execution_service import SessionExecutionService
from modules.trading.services.session_state import load_portfolio

from modules.live_trading.live import status as order_status


class RecordingVenue:
    # The live execution venue (research document 8.1). It does not send
    # anything: it records the order and returns None ("not filled yet"), so
    # the Portfolio stays unchanged until Kraken reports a fill. The order is
    # stored as pending in the candle's transaction and sent after the commit.
    def __init__(self):
        self.requests: list[OrderRequest] = []

    def submit(self, order: OrderRequest):
        self.requests.append(order)
        return None


def expected_price(order: OrderRequest) -> float:
    # Price the simulation would have used (ask/bid plus slippage), kept to
    # compare with the real fill price (AT-10).
    return make_fill(
        instrument_id=order.instrument_id, side=order.side, quantity=order.quantity,
        reference_price=order.reference_price, quote=order.quote, costs=order.costs,
        timestamp=order.timestamp, signal=order.signal,
    ).price


class LiveExecutionService(SessionExecutionService):
    # Same order sizing as Paper Trading (Portfolio.rebalance), but the result
    # is a pending live order instead of a simulated fill.

    def execute_signal(
        self, session: dict, *, instrument_id: int, signal: str, reference_price: float,
        candle_timestamp: datetime, quote=None, allocation_fraction: float | None = None,
        spread_rates=None, signal_id: int | None = None, conn=None, require_running: bool = False,
    ) -> dict | None:
        target = signal_to_target(session.get("principle"), signal)
        if target is None:
            return None

        with self._transaction(conn) as tx:
            locked = self._lock_session(session, tx, require_running)
            if locked is None:
                return None
            session_id = int(locked["id"])

            # One unfinished order per session (ATN-12): a new order would be
            # based on a position that is not known yet.
            if self.repository.get_unfinished_orders(session_id, conn=tx):
                self.repository.add_activity(
                    session_id, "candle_skipped",
                    f"Candle {candle_timestamp:%Y-%m-%d %H:%M} skipped: an earlier order is not finished yet.",
                    conn=tx,
                )
                return None

            # No fallback to the candle price with an estimated spread, as Paper
            # Trading does: a live order needs a real, fresh bid/ask (6.5.2, check 3).
            if quote is None or not quote.bid or not quote.ask:
                self.repository.add_activity(
                    session_id, "candle_skipped",
                    f"Candle {candle_timestamp:%Y-%m-%d %H:%M} skipped: no fresh bid/ask from Kraken.",
                    conn=tx,
                )
                return None

            return self._create_orders(
                locked, tx, instrument_id=instrument_id, target=target, signal=signal,
                reference_price=reference_price, candle_timestamp=candle_timestamp, quote=quote,
                allocation_fraction=allocation_fraction, spread_rates=spread_rates, signal_id=signal_id,
            )

    def _create_orders(
        self, locked: dict, tx, *, instrument_id, target, signal, reference_price, candle_timestamp,
        quote, allocation_fraction, spread_rates, signal_id,
    ) -> dict:
        settings = locked.get("settings") or {}
        session_id = int(locked["id"])
        portfolio = load_portfolio(locked, self.repository.get_positions(session_id, conn=tx))
        venue = RecordingVenue()

        portfolio.rebalance(
            instrument_id=int(instrument_id),
            target=target,
            reference_price=float(reference_price),
            timestamp=candle_timestamp,
            signal=str(signal).lower(),
            costs=self._costs(settings, spread_rates, instrument_id),
            allocation_fraction=self._allocation(settings) if allocation_fraction is None else float(allocation_fraction),
            sizing=self._sizing(settings),
            quote=quote,
            venue=venue,
        )
        self._log_skipped_orders(session_id, portfolio, tx)

        if not venue.requests:
            top_up = self._top_up(
                session_id, tx, portfolio, instrument_id=int(instrument_id), target=target,
                reference_price=float(reference_price), candle_timestamp=candle_timestamp,
                signal=str(signal).lower(), quote=quote, costs=self._costs(settings, spread_rates, instrument_id),
            )
            if top_up:
                venue.requests.append(top_up)

        orders = []
        for request in venue.requests:
            order = self.repository.create_live_order(
                tx,
                session_id=session_id,
                instrument_id=request.instrument_id,
                candle_timestamp=candle_timestamp,
                side=request.side,
                quantity=request.quantity,
                signal=request.signal,
                reference_price=request.reference_price,
                expected_price=expected_price(request),
                bid=request.quote.bid if request.quote else None,
                ask=request.quote.ask if request.quote else None,
                signal_id=signal_id,
                client_order_id=str(uuid.uuid4()),
            )
            self.repository.add_activity(
                session_id, "order_sent",
                f"{request.side.capitalize()} order for {request.quantity:.8f} stored, waiting to be sent "
                f"(client order id {order['client_order_id']}).",
                conn=tx,
            )
            orders.append(order)

        return {"orders": orders, "status": order_status.PENDING if orders else None}

    def _top_up(self, session_id: int, tx, portfolio, *, instrument_id: int, target: int, reference_price: float,
                candle_timestamp: datetime, signal: str, quote, costs) -> OrderRequest | None:
        # A buy that Kraken executed only in part ends as canceled or expired
        # with a filled quantity. The rest is never sent again by itself; the
        # next candle that still wants the position buys the missing part
        # (6.4.2). Only once per partial order: the top-up is the next order.
        if target != 1 or portfolio.position(instrument_id).direction != 1:
            return None
        last = next((order for order in self.repository.last_finished_orders(session_id, 5, conn=tx)
                     if int(order["instrument_id"]) == instrument_id), None)
        if not last or last["side"] != "buy" or last["status"] not in (order_status.CANCELED, order_status.EXPIRED):
            return None
        missing = float(last["quantity"]) - float(last.get("filled_quantity") or 0)
        if float(last.get("filled_quantity") or 0) <= 0 or missing <= 0:
            return None
        self.repository.add_activity(
            session_id, "order_sent",
            f"Order {last['client_order_id']} was executed in part; {missing:.8f} is bought at this candle.",
            conn=tx,
        )
        return OrderRequest(
            instrument_id=instrument_id, side="buy", quantity=missing, reference_price=reference_price,
            quote=quote, costs=costs, timestamp=candle_timestamp, signal=signal,
        )

    def create_exit_order(self, session: dict, tx, *, instrument_id: int, quantity: float, reference_price: float,
                          candle_timestamp: datetime, quote, signal: str = "exit_manual") -> dict:
        # Sell the session's own position (stop or emergency stop level 2,
        # 6.4.5, 6.5.4): never more than the session bought itself.
        request = OrderRequest(
            instrument_id=int(instrument_id), side="sell", quantity=float(quantity),
            reference_price=float(reference_price), quote=quote,
            costs=self._costs(session.get("settings") or {}, None, instrument_id),
            timestamp=candle_timestamp, signal=signal,
        )
        order = self.repository.create_live_order(
            tx, session_id=int(session["id"]), instrument_id=request.instrument_id,
            candle_timestamp=candle_timestamp, side="sell", quantity=request.quantity, signal=signal,
            reference_price=request.reference_price, expected_price=expected_price(request),
            bid=quote.bid if quote else None, ask=quote.ask if quote else None, signal_id=None,
            client_order_id=str(uuid.uuid4()),
        )
        self.repository.add_activity(
            int(session["id"]), "order_sent",
            f"Sell order for the open position ({quantity:.8f}) stored, waiting to be sent.", conn=tx,
        )
        return order

    def execute_pair_signal(self, *args, **kwargs):
        raise ValueError("Pairs trading is not supported live: the PoC is spot and long only (6.2.2).")
