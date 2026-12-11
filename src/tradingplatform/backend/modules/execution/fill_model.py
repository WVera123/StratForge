from __future__ import annotations

from datetime import datetime

from modules.execution.models import CostModel, Fill, Quote

# A quote older than this is not used; the candle price is used instead.
MAX_QUOTE_AGE_SECONDS = 30


def base_price(
    side: str,
    reference_price: float,
    quote: Quote | None,
    half_spread: float = 0.0,
) -> tuple[float, str]:
    # Price before slippage.
    #
    # Market buy -> best ask, market sell -> best bid (expert advice).
    # Without a quote (backtest on historical candles, or a stale feed) the
    # candle price is treated as the mid price and half of the estimated
    # spread is added for buys / subtracted for sells.
    if quote is not None:
        if side == "buy" and quote.ask:
            return float(quote.ask), "ask"
        if side == "sell" and quote.bid:
            return float(quote.bid), "bid"
    reference_price = float(reference_price)
    if half_spread > 0:
        factor = 1.0 + half_spread if side == "buy" else 1.0 - half_spread
        return reference_price * factor, "candle_spread"
    return reference_price, "candle"


def execution_price(side: str, base: float, costs: CostModel) -> float:
    slip = costs.slippage_rate
    return base * (1.0 + slip) if side == "buy" else base * (1.0 - slip)


def make_fill(
    *,
    instrument_id: int,
    side: str,
    quantity: float,
    reference_price: float,
    quote: Quote | None,
    costs: CostModel,
    timestamp: datetime,
    signal: str,
) -> Fill:
    half_spread = costs.spread_for(instrument_id) / 2.0
    base, source = base_price(side, reference_price, quote, half_spread)
    price = execution_price(side, base, costs)
    quantity = abs(float(quantity))

    if source in ("ask", "bid"):
        mid = quote.mid
    elif source == "candle_spread":
        mid = float(reference_price)
    else:
        mid = base
    spread_cost = abs(base - mid) * quantity if mid else 0.0
    limits = costs.limits_for(instrument_id)

    return Fill(
        instrument_id=int(instrument_id),
        side=side,
        quantity=quantity,
        price=price,
        reference_price=float(reference_price),
        fee=abs(price * quantity) * costs.taker_fee_rate,
        timestamp=timestamp,
        signal=signal,
        slippage_cost=abs(price - base) * quantity,
        spread_cost=spread_cost,
        price_source=source,
        bid=quote.bid if quote is not None else None,
        ask=quote.ask if quote is not None else None,
        extra=margin_rates(limits),
    )


def margin_rates(limits) -> dict:
    # The margin fees of the pair travel with the fill; the Portfolio charges
    # them when the fill closes a short (research document 6.2.2).
    return {
        "margin_open_rate": float(getattr(limits, "margin_open_rate", 0.0) or 0.0),
        "margin_rollover_rate": float(getattr(limits, "margin_rollover_rate", 0.0) or 0.0),
    }
