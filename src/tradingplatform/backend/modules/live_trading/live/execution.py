import uuid
from datetime import datetime

from modules.execution.fill_model import make_fill
from modules.execution.signals import signal_to_target
from modules.execution.venue import OrderRequest
from modules.trading.services.execution_service import SessionExecutionService
from modules.trading.services.session_state import is_spot_session, load_portfolio

from modules.live_trading import config
from modules.live_trading.live import status as order_status

EPSILON = 1e-12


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


def margin_flags(side: str, position_quantity: float, spot: bool) -> tuple[int | None, bool]:
    # A long position is bought and sold on the spot market. A short goes
    # through spot margin: a sell from flat (or adding to a short) opens it
    # with leverage, a buy while short closes it with reduce_only (6.2.2).
    # Returns (leverage, reduce_only).
    if spot:
        return None, False
    if side == "buy" and position_quantity < -EPSILON:
        return config.MARGIN_LEVERAGE, True
    if side == "sell" and position_quantity <= EPSILON:
        return config.MARGIN_LEVERAGE, False
    return None, False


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
            locked = self._ready(session, tx, require_running, candle_timestamp, [quote])
            if locked is None:
                return None
            settings = locked.get("settings") or {}
            costs = self._costs(settings, spread_rates, instrument_id)

            def rebalance(portfolio, venue):
                portfolio.rebalance(
                    instrument_id=int(instrument_id),
                    target=target,
                    reference_price=float(reference_price),
                    timestamp=candle_timestamp,
                    signal=str(signal).lower(),
                    costs=costs,
                    allocation_fraction=(
                        self._allocation(settings) if allocation_fraction is None else float(allocation_fraction)
                    ),
                    sizing=self._sizing(settings),
                    quote=quote,
                    venue=venue,
                )
                if not venue.requests:
                    top_up = self._top_up(
                        int(locked["id"]), tx, portfolio, instrument_id=int(instrument_id), target=target,
                        reference_price=float(reference_price), candle_timestamp=candle_timestamp,
                        signal=str(signal).lower(), quote=quote, costs=costs,
                    )
                    if top_up:
                        venue.requests.append(top_up)

            return self._create_orders(locked, tx, rebalance, candle_timestamp, signal_id)

    def execute_pair_signal(
        self, session: dict, *, signal: str, instrument1: int, instrument2: int, price1: float, price2: float,
        hedge_ratio: float, candle_timestamp: datetime, quote1=None, quote2=None, spread_rates=None,
        signal_id: int | None = None, conn=None, require_running: bool = False,
    ) -> list[dict]:
        # Pairs trading live (6.2.2): the long leg is a spot buy, the short leg
        # a spot margin sell. Both orders are stored in the candle's
        # transaction. A leg that is not filled is ordered again at the next
        # candle, because the target position of that leg is still not reached.
        target = signal_to_target(session.get("principle"), signal)
        if target is None:
            return []
        if price1 <= 0 or price2 <= 0:
            raise ValueError("Both pair prices must be greater than zero.")
        if float(hedge_ratio) == 0:
            raise ValueError("The pair-trading hedge ratio cannot be zero.")

        with self._transaction(conn) as tx:
            locked = self._ready(session, tx, require_running, candle_timestamp, [quote1, quote2])
            if locked is None:
                return []
            settings = locked.get("settings") or {}

            def rebalance(portfolio, venue):
                portfolio.rebalance_pair(
                    instrument1=int(instrument1),
                    instrument2=int(instrument2),
                    target=target,
                    price1=float(price1),
                    price2=float(price2),
                    hedge_ratio=float(hedge_ratio),
                    timestamp=candle_timestamp,
                    signal=str(signal).lower(),
                    costs=self._costs(settings, spread_rates, instrument1, instrument2),
                    allocation_fraction=self._allocation(settings),
                    sizing=self._sizing(settings),
                    quote1=quote1,
                    quote2=quote2,
                    venue=venue,
                )

            result = self._create_orders(locked, tx, rebalance, candle_timestamp, signal_id)
            return [result] if result["orders"] else []

    def _ready(self, session: dict, tx, require_running: bool, candle_timestamp: datetime, quotes: list):
        # The checks before a candle may lead to an order. Returns the locked
        # session, or None when the candle is skipped.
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
        if any(quote is None or not quote.bid or not quote.ask for quote in quotes):
            self.repository.add_activity(
                session_id, "candle_skipped",
                f"Candle {candle_timestamp:%Y-%m-%d %H:%M} skipped: no fresh bid/ask from Kraken.",
                conn=tx,
            )
            return None
        return locked

    def _create_orders(self, locked: dict, tx, rebalance, candle_timestamp: datetime, signal_id) -> dict:
        session_id = int(locked["id"])
        portfolio = load_portfolio(locked, self.repository.get_positions(session_id, conn=tx))
        venue = RecordingVenue()
        rebalance(portfolio, venue)
        self._log_skipped_orders(session_id, portfolio, tx)

        spot = is_spot_session(locked)
        orders = []
        for request in venue.requests:
            leverage, reduce_only = margin_flags(
                request.side, portfolio.position(request.instrument_id).quantity, spot,
            )
            orders.append(self._store(locked, tx, request, candle_timestamp, signal_id, leverage, reduce_only))

        return {"orders": orders, "status": order_status.PENDING if orders else None}

    def _store(self, session: dict, tx, request: OrderRequest, candle_timestamp: datetime, signal_id,
               leverage: int | None, reduce_only: bool) -> dict:
        session_id = int(session["id"])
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
            leverage=leverage,
            reduce_only=reduce_only,
        )
        kind = ""
        if leverage:
            kind = " margin (closes the short)" if reduce_only else " margin (opens a short)"
        self.repository.add_activity(
            session_id, "order_sent",
            f"{request.side.capitalize()}{kind} order for {request.quantity:.8f} stored, waiting to be sent "
            f"(client order id {order['client_order_id']}).",
            conn=tx,
        )
        return order

    def _top_up(self, session_id: int, tx, portfolio, *, instrument_id: int, target: int, reference_price: float,
                candle_timestamp: datetime, signal: str, quote, costs) -> OrderRequest | None:
        # An order that opens a position and that Kraken executed only in part
        # ends as canceled or expired with a filled quantity. The rest is never
        # sent again by itself; the next candle that still wants the position
        # orders the missing part (6.4.2): a buy for a long, a margin sell for
        # a short. Only once per partial order: the top-up is the next order.
        if target == 0 or portfolio.position(instrument_id).direction != target:
            return None
        side = "buy" if target > 0 else "sell"
        last = next((order for order in self.repository.last_finished_orders(session_id, 5, conn=tx)
                     if int(order["instrument_id"]) == instrument_id), None)
        if not last or last["side"] != side or last.get("reduce_only") \
                or last["status"] not in (order_status.CANCELED, order_status.EXPIRED):
            return None
        missing = float(last["quantity"]) - float(last.get("filled_quantity") or 0)
        if float(last.get("filled_quantity") or 0) <= 0 or missing <= 0:
            return None
        self.repository.add_activity(
            session_id, "order_sent",
            f"Order {last['client_order_id']} was executed in part; {missing:.8f} is "
            f"{'bought' if side == 'buy' else 'sold short'} at this candle.",
            conn=tx,
        )
        return OrderRequest(
            instrument_id=instrument_id, side=side, quantity=missing, reference_price=reference_price,
            quote=quote, costs=costs, timestamp=candle_timestamp, signal=signal,
        )

    def create_exit_order(self, session: dict, tx, *, instrument_id: int, quantity: float, reference_price: float,
                          candle_timestamp: datetime, quote, signal: str = "exit_manual") -> dict:
        # Close the session's own position (stop or emergency stop level 2,
        # 6.4.5, 6.5.4): never more than the session holds itself. A positive
        # quantity is a long that is sold; a negative one a short that is
        # bought back through spot margin with reduce_only (6.2.2).
        side = "sell" if quantity > 0 else "buy"
        leverage, reduce_only = margin_flags(side, float(quantity), is_spot_session(session))
        request = OrderRequest(
            instrument_id=int(instrument_id), side=side, quantity=abs(float(quantity)),
            reference_price=float(reference_price), quote=quote,
            costs=self._costs(session.get("settings") or {}, None, instrument_id),
            timestamp=candle_timestamp, signal=signal,
        )
        order = self.repository.create_live_order(
            tx, session_id=int(session["id"]), instrument_id=request.instrument_id,
            candle_timestamp=candle_timestamp, side=side, quantity=request.quantity, signal=signal,
            reference_price=request.reference_price, expected_price=expected_price(request),
            bid=quote.bid if quote else None, ask=quote.ask if quote else None, signal_id=None,
            client_order_id=str(uuid.uuid4()), leverage=leverage, reduce_only=reduce_only,
        )
        action = "Sell order for the open position" if side == "sell" else "Buy order that closes the short"
        self.repository.add_activity(
            int(session["id"]), "order_sent",
            f"{action} ({abs(quantity):.8f}) stored, waiting to be sent.", conn=tx,
        )
        return order
