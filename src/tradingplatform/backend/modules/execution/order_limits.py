from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Callable, Iterable

logger = logging.getLogger(__name__)

# Kraken's minimum order rules per pair (research document 6.2.3). An order
# below the minimum quantity or the minimum order value is rejected by Kraken,
# so StratForge does not place it either: backtests, paper trading and
# live trading then behave the same.


@dataclass(frozen=True)
class OrderLimits:
    min_quantity: float = 0.0  # Kraken "ordermin", in the base asset
    min_cost: float = 0.0  # Kraken "costmin", in the quote asset
    quantity_decimals: int | None = None  # Kraken "lot_decimals"
    # Spot margin fees of the pair for a short position (research document
    # 6.2.2), as fractions of the position value: once when the short opens,
    # and every 4 hours while it is open.
    margin_open_rate: float = 0.0
    margin_rollover_rate: float = 0.0

    def round_quantity(self, quantity: float) -> float:
        # Rounded down, so an order never costs more than the sizing allowed.
        if self.quantity_decimals is None or quantity <= 0:
            return max(0.0, quantity)
        factor = 10 ** self.quantity_decimals
        return math.floor(quantity * factor + 1e-9) / factor

    def minimum_value(self, price: float) -> float:
        # Smallest order value that meets both minimums at this price.
        return max(self.min_cost, self.min_quantity * max(0.0, price))

    def allows(self, quantity: float, price: float) -> bool:
        return quantity >= self.min_quantity and quantity * price >= self.min_cost


NO_LIMITS = OrderLimits()

# Kraken's margin opening fee and rollover fee per 4 hours per coin, as
# fractions, retrieved on 11 December 2026 (research document 6.2.2). Kraken
# gives a range; the highest value is used, as with the taker fee, so results
# are never too optimistic. A coin that is not listed gets the highest fee
# Kraken names for any pair (0.05%).
MARGIN_FEES: dict[str, tuple[float, float]] = {
    "BTC": (0.0002, 0.0002),
    "ETH": (0.0004, 0.0004),
    "SOL": (0.0004, 0.0004),
}
UNKNOWN_MARGIN_FEES = (0.0005, 0.0005)


def _pair(min_quantity: float, min_cost: float, base: str) -> OrderLimits:
    open_rate, rollover_rate = MARGIN_FEES.get(base, UNKNOWN_MARGIN_FEES)
    return OrderLimits(
        min_quantity=min_quantity, min_cost=min_cost, quantity_decimals=8,
        margin_open_rate=open_rate, margin_rollover_rate=rollover_rate,
    )


# Values from Kraken's public AssetPairs endpoint, retrieved on 8 December 2026.
# Kraken can change them; live trading reads them from AssetPairs at start-up.
KRAKEN_ORDER_LIMITS: dict[str, OrderLimits] = {
    "BTC/USD": _pair(0.00006, 0.5, "BTC"),
    "ETH/USD": _pair(0.002, 0.5, "ETH"),
    "SOL/USD": _pair(0.05, 0.5, "SOL"),
    "BTC/EUR": _pair(0.00006, 0.45, "BTC"),
    "ETH/EUR": _pair(0.002, 0.45, "ETH"),
    "SOL/EUR": _pair(0.05, 0.45, "SOL"),
}

# A pair that is not in the table still gets the highest known minimum order
# value, so no order is ever smaller than what Kraken accepts for any pair.
UNKNOWN_PAIR_LIMITS = OrderLimits(
    min_cost=0.5, margin_open_rate=UNKNOWN_MARGIN_FEES[0], margin_rollover_rate=UNKNOWN_MARGIN_FEES[1],
)

_CACHE_SECONDS = 600
_rows_cache: tuple[float, dict[int, dict]] | None = None

DEFAULT_QUOTE_ASSET = "USD"


def limits_for_symbol(symbol: str | None) -> OrderLimits:
    normalized = str(symbol or "").strip().upper().replace("XBT", "BTC")
    return KRAKEN_ORDER_LIMITS.get(normalized, UNKNOWN_PAIR_LIMITS)


def _pair_symbol(row: dict) -> str:
    # "BTC/USD" from base_asset and quote_asset; the symbol column when they are missing.
    base, quote = row.get("base_asset"), row.get("quote_asset")
    return f"{base}/{quote}" if base and quote else str(row.get("symbol") or "")


def _rows(currencies_fn: Callable[[], list[dict]] | None) -> dict[int, dict]:
    global _rows_cache
    now = time.monotonic()

    if _rows_cache and now - _rows_cache[0] < _CACHE_SECONDS:
        return _rows_cache[1]

    rows: dict[int, dict] = {}
    if currencies_fn is not None:
        try:
            rows = {int(row["id"]): dict(row) for row in currencies_fn() or []}
        except Exception:
            logger.exception("Could not read the instruments for the order limits")
            return {}

    _rows_cache = (now, rows)
    return rows


def _symbols(currencies_fn: Callable[[], list[dict]] | None) -> dict[int, str]:
    return {instrument_id: _pair_symbol(row) for instrument_id, row in _rows(currencies_fn).items()}


def symbol_for(instrument_id: int, currencies_fn: Callable[[], list[dict]] | None) -> str | None:
    return _symbols(currencies_fn).get(int(instrument_id))


def quote_asset_for(instrument_id: int | None, currencies_fn: Callable[[], list[dict]] | None) -> str:
    # The currency an instrument is priced and traded in ("USD", "EUR").
    if instrument_id is None:
        return DEFAULT_QUOTE_ASSET
    row = _rows(currencies_fn).get(int(instrument_id)) or {}
    return str(row.get("quote_asset") or DEFAULT_QUOTE_ASSET).upper()


def check_same_quote(instrument_ids: Iterable[int | None], currencies_fn: Callable[[], list[dict]] | None) -> str:
    # Pairs Trading holds both legs in one cash balance, so both must be priced
    # in the same currency. Returns that currency.
    quotes = {quote_asset_for(i, currencies_fn) for i in instrument_ids if i is not None}
    if len(quotes) > 1:
        raise ValueError(
            "Both cryptocurrencies must be priced in the same currency "
            f"({' and '.join(sorted(quotes))} cannot be combined)."
        )
    return quotes.pop() if quotes else DEFAULT_QUOTE_ASSET


def resolve_order_limits(
    instrument_ids: Iterable[int | None],
    currencies_fn: Callable[[], list[dict]] | None,
) -> dict[int, OrderLimits]:
    # {instrument_id: OrderLimits}. currencies_fn returns rows with id and symbol.
    symbols = _symbols(currencies_fn)
    return {
        int(instrument_id): limits_for_symbol(symbols.get(int(instrument_id)))
        for instrument_id in instrument_ids
        if instrument_id is not None
    }


def clear_cache() -> None:
    global _rows_cache
    _rows_cache = None
