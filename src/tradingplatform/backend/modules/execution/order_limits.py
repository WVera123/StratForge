from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Callable, Iterable

logger = logging.getLogger(__name__)

# Kraken's minimum order rules per pair (research document 6.2.3). An order
# below the minimum quantity or the minimum order value is rejected by Kraken,
# so the simulation does not place it either: backtests, paper trading and
# later live trading then behave the same.


@dataclass(frozen=True)
class OrderLimits:
    min_quantity: float = 0.0  # Kraken "ordermin", in the base asset
    min_cost: float = 0.0  # Kraken "costmin", in the quote asset
    quantity_decimals: int | None = None  # Kraken "lot_decimals"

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

# Values from Kraken's public AssetPairs endpoint, retrieved on 8 December 2026.
# Kraken can change them; live trading reads them from AssetPairs at start-up.
KRAKEN_ORDER_LIMITS: dict[str, OrderLimits] = {
    "BTC/USD": OrderLimits(min_quantity=0.00006, min_cost=0.5, quantity_decimals=8),
    "ETH/USD": OrderLimits(min_quantity=0.002, min_cost=0.5, quantity_decimals=8),
    "SOL/USD": OrderLimits(min_quantity=0.05, min_cost=0.5, quantity_decimals=8),
    "BTC/EUR": OrderLimits(min_quantity=0.00006, min_cost=0.45, quantity_decimals=8),
    "ETH/EUR": OrderLimits(min_quantity=0.002, min_cost=0.45, quantity_decimals=8),
    "SOL/EUR": OrderLimits(min_quantity=0.05, min_cost=0.45, quantity_decimals=8),
}

# A pair that is not in the table still gets the highest known minimum order
# value, so no order is ever smaller than what Kraken accepts for any pair.
UNKNOWN_PAIR_LIMITS = OrderLimits(min_cost=0.5)

_CACHE_SECONDS = 600
_symbols_cache: tuple[float, dict[int, str]] | None = None


def limits_for_symbol(symbol: str | None) -> OrderLimits:
    normalized = str(symbol or "").strip().upper().replace("XBT", "BTC")
    return KRAKEN_ORDER_LIMITS.get(normalized, UNKNOWN_PAIR_LIMITS)


def _symbols(currencies_fn: Callable[[], list[dict]] | None) -> dict[int, str]:
    global _symbols_cache
    now = time.monotonic()

    if _symbols_cache and now - _symbols_cache[0] < _CACHE_SECONDS:
        return _symbols_cache[1]

    symbols: dict[int, str] = {}
    if currencies_fn is not None:
        try:
            symbols = {int(row["id"]): str(row["symbol"]) for row in currencies_fn() or []}
        except Exception:
            logger.exception("Could not read the instrument symbols for the order limits")
            return {}

    _symbols_cache = (now, symbols)
    return symbols


def symbol_for(instrument_id: int, currencies_fn: Callable[[], list[dict]] | None) -> str | None:
    return _symbols(currencies_fn).get(int(instrument_id))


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
    global _symbols_cache
    _symbols_cache = None
