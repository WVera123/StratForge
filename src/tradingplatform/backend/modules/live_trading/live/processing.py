import logging
from datetime import datetime, timezone

from modules.execution.fill_model import margin_rates
from modules.execution.models import Fill
from modules.execution.order_limits import limits_for_symbol
from modules.trading.services.session_state import load_portfolio, persist_portfolio

from modules.live_trading.live import status as order_status

logger = logging.getLogger(__name__)

EPSILON = 1e-12

ACTIVITY_FOR_STATUS = {
    order_status.FILLED: "order_filled",
    order_status.CANCELED: "order_canceled",
    order_status.EXPIRED: "order_canceled",
    order_status.REJECTED: "order_rejected",
    order_status.NOT_PLACED: "order_not_placed",
    order_status.UNKNOWN: "order_unknown",
}


def _number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def parse_time(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.replace(".", "", 1).isdigit()):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def apply_status(repository, tx, order: dict, new_status: str, *, reason: str | None = None,
                 activity: str | None = None) -> bool:
    # Moves the order forward in its lifecycle and logs the step for the user.
    if not order_status.may_move(order["status"], new_status):
        return False

    fields = {"status": new_status}
    now = datetime.now(timezone.utc)
    if reason:
        fields["status_reason"] = reason[:500]
    if new_status in (order_status.OPEN, order_status.PARTIALLY_FILLED) and not order.get("acknowledged_at"):
        fields["acknowledged_at"] = now
    if order_status.is_finished(new_status):
        fields["finished_at"] = now

    repository.update_order(int(order["id"]), conn=tx, **fields)
    order.update(fields)

    activity = activity or ACTIVITY_FOR_STATUS.get(new_status)
    if new_status == order_status.FILLED and order.get("user_id"):
        # Information only: an executed order asks for no action (6.5.6).
        repository.add_notification(
            int(order["user_id"]), "order_filled", "Order executed",
            f"{order['side'].capitalize()} {_number(order.get('filled_quantity')):.8f} at "
            f"{_number(order.get('fill_price')):.2f} (session #{order['session_id']}).",
            session_id=int(order["session_id"]), conn=tx,
        )

    if activity:
        filled = _number(order.get("filled_quantity"))
        detail = f" Filled {filled:.8f} at {(_number(order.get('fill_price'))):.2f}." if filled > 0 else ""
        reason_text = f" Reason: {reason}." if reason else ""
        repository.add_activity(
            int(order["session_id"]), activity,
            f"{order['side'].capitalize()} order {order.get('client_order_id')} is {new_status.replace('_', ' ')}."
            f"{detail}{reason_text}",
            conn=tx,
        )
    return True


def auto_pause(repository, session_id: int, reason: str, tx, notify: bool = True) -> bool:
    # An automatic pause never closes a position (RISK-07). Only a running
    # session is paused; the user resumes it (6.5.3).
    session = repository.get_session(session_id, conn=tx, for_update=True)
    if not session or session["status"] != "running":
        return False
    repository.set_live_status(session_id, "paused", reason=reason, conn=tx)
    repository.add_activity(session_id, "auto_paused", f"Session paused automatically: {reason}.", conn=tx)
    if not notify:
        return True
    # Asks for action (6.5.6).
    loss = "loss limit" in reason
    repository.add_notification(
        int(session["user_id"]), "loss_limit" if loss else "auto_paused",
        "Loss limit reached, session paused" if loss else "Live session paused",
        f"Session #{session_id} was paused: {reason}. Open positions stay. Check the session and resume it "
        "when you agree.",
        session_id=session_id, action_required=True, conn=tx,
    )
    return True


def book_fill(
    repository, tx, order: dict, *, exec_id: str, quantity: float, price: float, fee: float,
    fee_asset: str | None, executed_at: datetime, source: str, raw: dict | None = None,
) -> bool:
    # One execution from Kraken: the position, cash and trades of the session
    # follow the real fill, not the order that was sent (6.4.2, ATN-13).
    # Returns False when the execution was already booked.
    if quantity <= EPSILON or price <= 0:
        return False

    if not repository.record_fill(
        tx, order_id=int(order["id"]), exec_id=str(exec_id), quantity=quantity, price=price, fee=fee,
        fee_asset=fee_asset, executed_at=executed_at, source=source, raw=raw,
    ):
        return False

    session_id = int(order["session_id"])
    session = repository.get_session(session_id, conn=tx, for_update=True)
    portfolio = load_portfolio(session, repository.get_positions(session_id, conn=tx))

    fill = Fill(
        instrument_id=int(order["instrument_id"]),
        side=order["side"],
        quantity=quantity,
        price=price,
        reference_price=_number(order.get("reference_price")),
        fee=fee,
        timestamp=executed_at,
        signal=order.get("signal") or "",
        price_source="exchange",
        bid=order.get("bid"),
        ask=order.get("ask"),
        # Kraken's margin fees of the pair, for a fill that closes a short (6.2.2).
        extra=margin_rates(limits_for_symbol(repository.instrument_symbol(int(order["instrument_id"])))),
    )
    trade = portfolio.apply_fill(fill)
    persist_portfolio(repository, session_id, portfolio, trades=[trade] if trade else [], conn=tx)
    if fill.extra.get("margin_fee"):
        # Kraken books the opening and rollover fees in the ledger, not in the
        # execution; until the practical test shows where (6.4.7, point 10),
        # the session books them at the rates of the pair.
        repository.add_activity(
            session_id, "margin_fee",
            f"Margin fees of the closed short booked: {fill.extra['margin_fee']:.4f} (opening fee and "
            "rollover fees per 4 hours, at Kraken's rates for this pair).",
            conn=tx,
        )

    # Order totals: volume-weighted fill price, total fee, and the slippage
    # against the bid/ask at the moment of the decision (implementation shortfall).
    old_filled = _number(order.get("filled_quantity"))
    filled = old_filled + quantity
    average = (_number(order.get("fill_price")) * old_filled + price * quantity) / filled
    decision_price = _number(order.get("ask") if order["side"] == "buy" else order.get("bid")) or _number(
        order.get("expected_price")
    )
    direction = 1 if order["side"] == "buy" else -1
    slippage = (average - decision_price) * filled * direction if decision_price > 0 else 0.0

    fields = {
        "filled_quantity": filled,
        "fill_price": average,
        "fee": _number(order.get("fee")) + fee,
        "slippage": slippage,
    }
    repository.update_order(int(order["id"]), conn=tx, **fields)
    order.update(fields)
    return True


class ExecutionProcessor:
    # Handles the execution reports of Kraken (WebSocket `executions`) and the
    # trades found with a REST lookup (research document 8.2, Execution Listener).
    def __init__(self, repository):
        self.repository = repository

    def handle_execution(self, user_id: int, event: dict) -> str:
        client_order_id = event.get("cl_ord_id")
        exchange_order_id = event.get("order_id")

        with self.repository.transaction() as tx:
            order = None
            if client_order_id:
                order = self.repository.find_order(client_order_id=client_order_id, conn=tx, for_update=True)
            if order is None and exchange_order_id:
                order = self.repository.find_order(exchange_order_id=exchange_order_id, conn=tx, for_update=True)

            if order is None:
                # An order StratForge did not place: the user trades on Kraken
                # directly (6.4.5). Reconciliation (phase 4d) checks the balance.
                logger.info("Execution for an order without a StratForge id (external): %s", exchange_order_id)
                return "external"

            if int(order["user_id"]) != int(user_id):
                logger.warning("Execution for order %s arrived on the connection of another user", order["id"])
                return "ignored"

            if exchange_order_id and not order.get("exchange_order_id"):
                self.repository.update_order(int(order["id"]), conn=tx, exchange_order_id=exchange_order_id)
                order["exchange_order_id"] = exchange_order_id

            booked = False
            if event.get("exec_type") in ("trade", "filled") and event.get("exec_id") and _number(event.get("last_qty")) > 0:
                price = _number(event.get("last_price"))
                fee, fee_asset = self._fee(event, price)
                booked = book_fill(
                    self.repository, tx, order,
                    exec_id=event["exec_id"], quantity=_number(event["last_qty"]), price=price, fee=fee,
                    fee_asset=fee_asset, executed_at=parse_time(event.get("timestamp") or datetime.now(timezone.utc)),
                    source="websocket", raw=event,
                )

            new_status = order_status.from_kraken(event.get("order_status"), _number(order.get("filled_quantity")))
            if new_status:
                reason = event.get("reason") if new_status in (order_status.CANCELED, order_status.EXPIRED) else None
                apply_status(self.repository, tx, order, new_status, reason=reason)

            return "booked" if booked else "updated"

    @staticmethod
    def _fee(event: dict, price: float) -> tuple[float, str | None]:
        # With oflags=fciq the fee is paid in the quote currency (6.4.2). A fee
        # in the base currency is converted at the fill price and logged:
        # that would mean fciq did not work (6.4.7, point 3).
        symbol = str(event.get("symbol") or "")
        base, _, _quote = symbol.partition("/")
        total, assets = 0.0, set()
        for item in event.get("fees") or []:
            quantity = _number(item.get("qty"))
            asset = str(item.get("asset") or "")
            assets.add(asset)
            if base and asset.upper() in (base.upper(), "XBT" if base.upper() == "BTC" else base.upper()):
                logger.warning("Fee for %s paid in the base currency %s; converted at %.2f", event.get("order_id"), asset, price)
                quantity *= price
            total += quantity
        return total, ",".join(sorted(assets)) or None

    def book_rest_trades(self, tx, order: dict, trades: dict) -> int:
        # Trades found through QueryTrades after a lookup (6.4.3). Kraken's
        # trade id is also the exec_id of the WebSocket feed, so a trade that
        # was already booked from the feed is skipped.
        booked = 0
        for trade_id, trade in sorted(trades.items(), key=lambda item: _number(item[1].get("time"))):
            if book_fill(
                self.repository, tx, order,
                exec_id=trade_id, quantity=_number(trade.get("vol")), price=_number(trade.get("price")),
                fee=_number(trade.get("fee")), fee_asset=None, executed_at=parse_time(trade.get("time")),
                source="rest", raw=trade,
            ):
                booked += 1
        return booked
