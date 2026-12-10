from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime

from modules.execution.costs import taker_fee_percent
from modules.execution.order_limits import NO_LIMITS, OrderLimits


def _positive(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


@dataclass(frozen=True)
class Quote:
    #Best bid/ask at the moment an order is executed.

    bid: float | None
    ask: float | None
    last: float | None = None
    timestamp: datetime | None = None

    @classmethod
    def from_mapping(cls, data: dict | None) -> "Quote | None":
        if not data:
            return None
        quote = cls(
            bid=_positive(data.get("bid")),
            ask=_positive(data.get("ask")),
            last=_positive(data.get("last")),
            timestamp=data.get("timestamp") or data.get("updated_at"),
        )
        return quote if quote.bid or quote.ask else None

    @property
    def mid(self) -> float | None:
        if self.bid and self.ask:
            return (self.bid + self.ask) / 2.0
        return self.bid or self.ask


@dataclass(frozen=True)
class CostModel:
    #Execution costs as fractions (0.001 = 0.1%).
    # Every order is a market order, so only the taker fee applies.

    taker_fee_rate: float = 0.0
    slippage_rate: float = 0.0
    # Full bid/ask spread as a fraction of the price. Only used when there
    # is no live quote (backtests, stale feed): buys then pay half the
    # spread above the candle price, sells receive half below it.
    spread_rate: float = 0.0
    # Per-instrument overrides of spread_rate: ((instrument_id, rate), ...).
    spread_rates: tuple = ()
    # Minimum order rules of the exchange: ((instrument_id, OrderLimits), ...).
    order_limits: tuple = ()

    @staticmethod
    def _percent(settings: dict, *keys: str) -> float:
        for key in keys:
            value = settings.get(key)
            if value is not None:
                return max(0.0, float(value)) / 100.0
        return 0.0

    @classmethod
    def from_settings(cls, settings: dict | None) -> "CostModel":
        #User settings store fees and slippage as percentages (0.1 = 0.1%).
        settings = settings or {}
        return cls(
            taker_fee_rate=taker_fee_percent(settings, "takerFee", "taker_fee") / 100.0,
            slippage_rate=cls._percent(settings, "slippage", "slippage_rate"),
            spread_rate=cls._percent(settings, "spread"),
        )

    def with_slippage_bps(self, bps: float) -> "CostModel":
        return replace(self, slippage_rate=max(0.0, float(bps)) / 10_000.0)

    def with_spreads(self, rates: dict[int, float] | None) -> "CostModel":
        if not rates:
            return self
        merged = dict(self.spread_rates)
        merged.update({int(k): max(0.0, float(v)) for k, v in rates.items() if v is not None})
        return replace(self, spread_rates=tuple(sorted(merged.items())))

    def with_order_limits(self, limits: dict[int, OrderLimits] | None) -> "CostModel":
        if not limits:
            return self
        merged = dict(self.order_limits)
        merged.update({int(k): v for k, v in limits.items() if v is not None})
        return replace(self, order_limits=tuple(sorted(merged.items())))

    def limits_for(self, instrument_id: int | None) -> OrderLimits:
        if instrument_id is not None:
            for key, limits in self.order_limits:
                if key == int(instrument_id):
                    return limits
        return NO_LIMITS

    def spread_for(self, instrument_id: int | None) -> float:
        if instrument_id is not None:
            for key, rate in self.spread_rates:
                if key == int(instrument_id):
                    return rate
        return self.spread_rate


@dataclass
class Fill:
    #One executed (simulated) market order.

    instrument_id: int
    side: str  # "buy" | "sell"
    quantity: float
    price: float  # execution price incl. slippage
    reference_price: float  # candle price the order was based on
    fee: float
    timestamp: datetime
    signal: str
    slippage_cost: float = 0.0
    spread_cost: float = 0.0
    price_source: str = "candle"  # "ask" | "bid" | "candle"
    bid: float | None = None
    ask: float | None = None
    extra: dict = field(default_factory=dict)

    @property
    def direction(self) -> int:
        return 1 if self.side == "buy" else -1
