# Order lifecycle of a live order (research document 6.4.2).

PENDING = "pending"
UNKNOWN = "unknown"
OPEN = "open"
PARTIALLY_FILLED = "partially_filled"
FILLED = "filled"
CANCELED = "canceled"
EXPIRED = "expired"
REJECTED = "rejected"
NOT_PLACED = "not_placed"

UNFINISHED = (PENDING, UNKNOWN, OPEN, PARTIALLY_FILLED)
FINISHED = (FILLED, CANCELED, EXPIRED, REJECTED, NOT_PLACED)

# A status only moves forward: an update that arrives late (a REST answer
# after the WebSocket already reported the fill) never moves it back.
_RANK = {PENDING: 0, UNKNOWN: 1, OPEN: 2, PARTIALLY_FILLED: 3}

# Kraken REST `status` and WebSocket `order_status` to the StratForge status.
_KRAKEN = {
    "pending": OPEN,
    "pending_new": OPEN,
    "new": OPEN,
    "open": OPEN,
    "partially_filled": PARTIALLY_FILLED,
    "filled": FILLED,
    "closed": FILLED,
    "canceled": CANCELED,
    "expired": EXPIRED,
}


def is_finished(status: str) -> bool:
    return status in FINISHED


def may_move(current: str, new: str) -> bool:
    if current == new or is_finished(current):
        return False
    if is_finished(new):
        return True
    return _RANK.get(new, -1) > _RANK.get(current, -1)


def from_kraken(kraken_status: str | None, filled_quantity: float = 0.0) -> str | None:
    status = _KRAKEN.get(str(kraken_status or "").lower())
    if status == OPEN and filled_quantity > 0:
        return PARTIALLY_FILLED
    return status
