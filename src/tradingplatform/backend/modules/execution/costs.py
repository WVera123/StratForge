from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Iterable

import pandas as pd

# Highest Kraken spot taker fee (30-day volume under $ 2,500). Used when a
# user has not entered a fee, so results are never too optimistic.
DEFAULT_TAKER_FEE_PERCENT = 0.80
# Matching maker fee of that tier (limit orders). Stored with the settings;
# signals are executed as market orders, so it is not charged yet.
DEFAULT_MAKER_FEE_PERCENT = 0.40

# Warn when the gross return per trade is below this multiple of the
# round-trip costs (expert interview risk management, B 1.2).
WARNING_COST_MULTIPLE = 2.0

SECONDS_PER_YEAR = 365 * 24 * 60 * 60

# Kraken charges the margin rollover fee once every 4 hours that a short is
# open (research document 6.2.2).
ROLLOVER_SECONDS = 4 * 60 * 60


def _fee_percent(settings: dict | None, keys: tuple, default: float) -> float:
    settings = settings or {}
    for key in keys:
        value = settings.get(key)
        if value is not None:
            try:
                return max(0.0, float(value))
            except (TypeError, ValueError):
                break
    return default


def taker_fee_percent(settings: dict | None, *keys: str) -> float:
    # Taker fee in percent from user settings; missing -> the default.
    return _fee_percent(settings, keys or ("takerFee", "taker_fee"), DEFAULT_TAKER_FEE_PERCENT)


def maker_fee_percent(settings: dict | None, *keys: str) -> float:
    # Maker fee in percent from user settings; missing -> the default.
    return _fee_percent(settings, keys or ("makerFee", "maker_fee"), DEFAULT_MAKER_FEE_PERCENT)


def _number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _utc(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        result = pd.Timestamp(value).to_pydatetime()
    except (TypeError, ValueError):
        return None
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result


def order_spread_cost(order: dict) -> float:
    # Half-spread paid by a stored session order, relative to the mid price.
    # fill_price = base +/- slippage, so the base is recovered from the
    # stored slippage cost.
    quantity = abs(_number(order.get("quantity")))
    fill_price = _number(order.get("fill_price"))
    if quantity <= 0 or fill_price <= 0:
        return 0.0

    source = str(order.get("price_source") or "").lower()
    if source not in {"ask", "bid", "candle_spread"}:
        return 0.0

    side = str(order.get("side") or "").lower()
    slip_per_unit = abs(_number(order.get("slippage"))) / quantity
    base = fill_price - slip_per_unit if side == "buy" else fill_price + slip_per_unit

    bid = _number(order.get("bid"))
    ask = _number(order.get("ask"))
    if source in {"ask", "bid"} and bid > 0 and ask > 0:
        mid = (bid + ask) / 2.0
    else:
        mid = _number(order.get("reference_price"))
    if mid <= 0:
        return 0.0
    return abs(base - mid) * quantity


def cost_summary(
    *,
    net_result: float,
    fees: float,
    slippage: float,
    spread: float,
    closed_trades: Iterable[dict],
    initial_capital: float,
    start: Any,
    end: Any,
    taker_fee_rate: float,
    slippage_rate: float,
    spread_rate: float = 0.0,
    margin_fees: float = 0.0,
) -> dict:
    # Result before and after costs, gross return per trade against the
    # round-trip costs, estimated costs per year and the warning (RISK-17).
    #
    # Costs = fees + slippage + spread. The gross result is the net result
    # plus those costs. margin_fees is the part of the fees that Kraken charges
    # for shorts through spot margin (research document 6.2.2). Per-trade percentages are relative to the entry value
    # of the closed trades; both use the same base, so the warning
    # (gross < 2 x costs) does not depend on it.
    fees = max(0.0, _number(fees))
    slippage = max(0.0, _number(slippage))
    spread = max(0.0, _number(spread))
    total_costs = fees + slippage + spread
    net_result = _number(net_result)
    gross_result = net_result + total_costs

    trades = list(closed_trades or [])
    round_trips = len(trades)
    entry_value = sum(
        abs(_number(t.get("entry_price")) * _number(t.get("quantity"))) for t in trades
    )

    expected_round_trip_pct = (
        2.0 * (_number(taker_fee_rate) + _number(slippage_rate)) + _number(spread_rate)
    ) * 100.0

    avg_gross_per_trade = gross_result / round_trips if round_trips else None
    avg_cost_per_trade = total_costs / round_trips if round_trips else None
    avg_net_per_trade = net_result / round_trips if round_trips else None

    if round_trips and entry_value > 0:
        avg_gross_per_trade_pct = gross_result / entry_value * 100.0
        round_trip_cost_pct = total_costs / entry_value * 100.0
    else:
        avg_gross_per_trade_pct = None
        round_trip_cost_pct = None

    start_ts = _utc(start)
    end_ts = _utc(end)
    period_days = None
    round_trips_per_year = None
    costs_per_year = None
    if start_ts and end_ts and end_ts > start_ts:
        years = (end_ts - start_ts).total_seconds() / SECONDS_PER_YEAR
        period_days = years * 365.0
        if years > 0:
            round_trips_per_year = round_trips / years
            costs_per_year = total_costs / years

    initial_capital = _number(initial_capital)
    costs_per_year_pct = (
        costs_per_year / initial_capital * 100.0
        if costs_per_year is not None and initial_capital > 0 else None
    )

    warning = bool(round_trips) and gross_result < WARNING_COST_MULTIPLE * total_costs

    return {
        "net_result": net_result,
        "gross_result": gross_result,
        "total_costs": total_costs,
        "fees": fees,
        "margin_fees": min(fees, max(0.0, _number(margin_fees))),
        "slippage": slippage,
        "spread": spread,
        "net_return_percentage": net_result / initial_capital * 100.0 if initial_capital > 0 else None,
        "gross_return_percentage": gross_result / initial_capital * 100.0 if initial_capital > 0 else None,
        "round_trips": round_trips,
        "avg_gross_per_trade": avg_gross_per_trade,
        "avg_cost_per_trade": avg_cost_per_trade,
        "avg_net_per_trade": avg_net_per_trade,
        "avg_gross_per_trade_percentage": avg_gross_per_trade_pct,
        "round_trip_cost_percentage": round_trip_cost_pct,
        "expected_round_trip_cost_percentage": expected_round_trip_pct,
        "warning_threshold_percentage": (
            WARNING_COST_MULTIPLE * round_trip_cost_pct if round_trip_cost_pct is not None else None
        ),
        "period_days": period_days,
        "round_trips_per_year": round_trips_per_year,
        "costs_per_year": costs_per_year,
        "costs_per_year_percentage": costs_per_year_pct,
        "taker_fee_percentage": _number(taker_fee_rate) * 100.0,
        "default_taker_fee_percentage": DEFAULT_TAKER_FEE_PERCENT,
        "warning_multiple": WARNING_COST_MULTIPLE,
        "warning": warning,
    }


def rollover_periods(opened_at: Any, closed_at: Any) -> int:
    # Completed 4-hour periods between opening and closing a short.
    start, end = _utc(opened_at), _utc(closed_at)
    if start is None or end is None or end <= start:
        return 0
    return int((end - start).total_seconds() // ROLLOVER_SECONDS)


def margin_cost(entry_value: float, opened_at: Any, closed_at: Any, open_rate: float, rollover_rate: float) -> float:
    # Opening fee plus the rollover fees of a short, on the borrowed value
    # (research document 6.2.2). Comes on top of the taker fee.
    entry_value = abs(_number(entry_value))
    if entry_value <= 0:
        return 0.0
    periods = rollover_periods(opened_at, closed_at)
    return entry_value * (max(0.0, _number(open_rate)) + periods * max(0.0, _number(rollover_rate)))


def margin_fees_of_trades(trades: Iterable[dict], limits_for) -> float:
    # Margin fees of the closed shorts, with the same formula the Portfolio
    # uses when a short closes. limits_for(instrument_id) gives the pair's
    # OrderLimits with its margin rates.
    total = 0.0
    for trade in trades or []:
        if str(trade.get("side") or "").lower() != "short":
            continue
        limits = limits_for(trade.get("instrument_id"))
        total += margin_cost(
            _number(trade.get("entry_price")) * abs(_number(trade.get("quantity"))),
            trade.get("entry_timestamp"), trade.get("exit_timestamp"),
            getattr(limits, "margin_open_rate", 0.0), getattr(limits, "margin_rollover_rate", 0.0),
        )
    return total
