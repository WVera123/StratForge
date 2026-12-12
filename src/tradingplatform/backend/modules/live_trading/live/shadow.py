# Comparison of a live session with its shadow session in Paper Trading
# (research document 6.6.2, AT-14). Both sessions run the same strategy at
# the same candle close, so a difference comes only from the execution.
# Implementation shortfall after Perold (1988): the price at the moment of
# the decision (the close of the signal candle) against the price paid.
from datetime import datetime, timezone

from modules.live_trading.live.risk import RISK_REASON_PREFIX

BPS = 10_000
# Orders that did not lead to a position at Kraken.
NOT_EXECUTED = ("rejected", "not_placed", "canceled", "expired")


def _number(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _utc(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _key(order: dict) -> tuple:
    return int(order["instrument_id"]), _utc(order["candle_timestamp"]), str(order["side"])


def _worse_bps(side: str, actual: float | None, benchmark: float | None) -> float | None:
    # In basis points; positive means worse for the user: paid more on a buy,
    # received less on a sell.
    if not actual or not benchmark or actual <= 0 or benchmark <= 0:
        return None
    value = (actual - benchmark) / benchmark * BPS
    return round(value if side == "buy" else -value, 2)


def _fee_rate_pct(fee, quantity, price) -> float | None:
    fee, quantity, price = _number(fee), _number(quantity), _number(price)
    if fee is None or not quantity or not price:
        return None
    return round(fee / (abs(quantity) * price) * 100, 4)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def describe(values: list[float | None]) -> dict:
    # Descriptive only (6.6.2, limitation): with tens of orders the result is
    # a measurement, not a test. Percentiles because signals often come with
    # large price moves, when slippage is higher (Bijlage B, 1.1).
    present = [float(v) for v in values if v is not None]
    if not present:
        return {"count": 0, "mean": None, "median": None, "p75": None, "p90": None}
    return {
        "count": len(present),
        "mean": round(sum(present) / len(present), 2),
        "median": round(_percentile(present, 0.5), 2),
        "p75": round(_percentile(present, 0.75), 2),
        "p90": round(_percentile(present, 0.9), 2),
    }


def _first_fill_times(fills: list[dict]) -> dict[int, datetime]:
    first = {}
    for fill in fills:
        order_id = int(fill["order_id"])
        executed = _utc(fill.get("executed_at"))
        if executed is not None and (order_id not in first or executed < first[order_id]):
            first[order_id] = executed
    return first


def _seconds(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    return round((end - start).total_seconds(), 3)


def compare_order(live: dict, shadow: dict | None, first_fill: datetime | None) -> dict:
    side = str(live["side"])
    executed = live.get("status") not in NOT_EXECUTED and _number(live.get("fill_price"))
    price = _number(live.get("fill_price")) if executed else None
    live_quantity = _number(live.get("filled_quantity")) or (_number(live.get("quantity")) if executed else 0.0)
    shadow_price = _number(shadow.get("fill_price")) if shadow else None
    shadow_quantity = _number(shadow.get("quantity")) if shadow else None
    bid, ask = _number(live.get("bid")), _number(live.get("ask"))
    candle_close = _utc(live.get("candle_timestamp"))
    sent_at = _utc(live.get("sent_at"))

    volume_deviation = None
    if shadow_quantity and live_quantity is not None:
        volume_deviation = round((abs(live_quantity) - abs(shadow_quantity)) / abs(shadow_quantity) * 100, 2)

    return {
        "order_id": int(live["id"]),
        "shadow_order_id": int(shadow["id"]) if shadow else None,
        "instrument_id": int(live["instrument_id"]),
        "candle_timestamp": live.get("candle_timestamp"),
        "side": side,
        "status": live.get("status"),
        "live_price": price,
        "shadow_price": shadow_price,
        "price_deviation_bps": _worse_bps(side, price, shadow_price),
        "implementation_shortfall_bps": _worse_bps(side, price, _number(live.get("reference_price"))),
        "slippage_bps": _worse_bps(side, price, ask if side == "buy" else bid),
        "live_fee": _number(live.get("fee")) if executed else None,
        "shadow_fee": _number(shadow.get("fee")) if shadow else None,
        "live_fee_rate_pct": _fee_rate_pct(live.get("fee"), live_quantity, price) if executed else None,
        "shadow_fee_rate_pct": _fee_rate_pct(shadow.get("fee"), shadow_quantity, shadow_price) if shadow else None,
        "live_quantity": live_quantity,
        "shadow_quantity": shadow_quantity,
        "volume_deviation_pct": volume_deviation,
        "latency_to_send_s": _seconds(candle_close, sent_at),
        "latency_to_fill_s": _seconds(sent_at, first_fill) if executed else None,
    }


def _fee_deviation(row: dict) -> float | None:
    live, shadow = row["live_fee_rate_pct"], row["shadow_fee_rate_pct"]
    return round(live - shadow, 4) if live is not None and shadow is not None else None


def _equity_difference(live_curve: list[dict], shadow_curve: list[dict], initial: float) -> dict:
    # The total effect of all differences, as % of the starting capital.
    if not initial or not live_curve or not shadow_curve:
        return {"current_pct": None, "series": []}
    shadow_by_time = {point["timestamp"]: _number(point.get("equity")) for point in shadow_curve}
    series = []
    last_shadow = None
    for point in live_curve:
        last_shadow = shadow_by_time.get(point["timestamp"], last_shadow)
        live_equity = _number(point.get("equity"))
        if live_equity is None or last_shadow is None:
            continue
        series.append({
            "timestamp": point["timestamp"],
            "live_equity": live_equity,
            "shadow_equity": last_shadow,
            "difference_pct": round((live_equity - last_shadow) / initial * 100, 4),
        })
    live_last = _number(live_curve[-1].get("equity"))
    shadow_last = _number(shadow_curve[-1].get("equity"))
    current = (round((live_last - shadow_last) / initial * 100, 4)
               if live_last is not None and shadow_last is not None else None)
    return {"current_pct": current, "live_equity": live_last, "shadow_equity": shadow_last, "series": series}


def compare_sessions(
    live_orders: list[dict], shadow_orders: list[dict], fills: list[dict],
    live_curve: list[dict], shadow_curve: list[dict], initial_capital: float,
) -> dict:
    # Live and shadow orders are paired per candle, pair and side (6.6.2).
    shadow_by_key: dict[tuple, list[dict]] = {}
    for order in sorted(shadow_orders, key=lambda o: int(o["id"])):
        shadow_by_key.setdefault(_key(order), []).append(order)

    first_fill = _first_fill_times(fills)
    rows = []
    failed = refused_by_risk = 0
    for live in sorted(live_orders, key=lambda o: int(o["id"])):
        candidates = shadow_by_key.get(_key(live))
        shadow = candidates.pop(0) if candidates else None
        row = compare_order(live, shadow, first_fill.get(int(live["id"])))
        rows.append(row)
        # A shadow order whose live order never reached a position (6.6.2),
        # with apart the orders the Risk Manager refused (6.5.2).
        if shadow is not None and row["status"] in NOT_EXECUTED:
            failed += 1
            if str(live.get("status_reason") or "").startswith(RISK_REASON_PREFIX):
                refused_by_risk += 1

    # Shadow orders without a live order at that candle: the live session
    # skipped the candle (open order, paused, refused before storing).
    unmatched_shadow = [order for orders in shadow_by_key.values() for order in orders]
    executed = [row for row in rows if row["live_price"] is not None]

    return {
        "orders": rows,
        "summary": {
            "matched_orders": sum(1 for row in rows if row["shadow_order_id"] is not None),
            "price_deviation_bps": describe([row["price_deviation_bps"] for row in executed]),
            "implementation_shortfall_bps": describe([row["implementation_shortfall_bps"] for row in executed]),
            "slippage_bps": describe([row["slippage_bps"] for row in executed]),
            "fee_deviation_pct_points": describe([_fee_deviation(row) for row in executed]),
            "volume_deviation_pct": describe([row["volume_deviation_pct"] for row in executed]),
            "latency_to_send_s": describe([row["latency_to_send_s"] for row in rows]),
            "latency_to_fill_s": describe([row["latency_to_fill_s"] for row in executed]),
            "missing_orders": {
                "total": failed + len(unmatched_shadow),
                "not_executed": failed,
                "refused_by_risk_manager": refused_by_risk,
                "no_live_order": len(unmatched_shadow),
            },
            "live_only_orders": sum(1 for row in rows if row["shadow_order_id"] is None),
        },
        "unmatched_shadow_orders": [
            {"shadow_order_id": int(o["id"]), "instrument_id": int(o["instrument_id"]),
             "candle_timestamp": o.get("candle_timestamp"), "side": o.get("side"),
             "shadow_price": _number(o.get("fill_price")), "shadow_quantity": _number(o.get("quantity"))}
            for o in sorted(unmatched_shadow, key=lambda o: int(o["id"]))
        ],
        "equity_difference": _equity_difference(live_curve, shadow_curve, float(initial_capital or 0)),
    }


def slippage_advice(summary: dict, configured_slippage_pct: float) -> dict | None:
    # 6.6.2: when the real slippage is structurally above the setting, the
    # backtest and paper results are too optimistic. Advice, never automatic.
    median = summary["slippage_bps"]["median"]
    if median is None or summary["slippage_bps"]["count"] < 5:
        return None
    configured_bps = float(configured_slippage_pct or 0) * 100
    if median <= configured_bps:
        return None
    return {
        "configured_pct": float(configured_slippage_pct or 0),
        "measured_median_pct": round(median / 100, 4),
        "message": (f"The measured slippage (median {median / 100:.3f}%) is above the setting "
                    f"({float(configured_slippage_pct or 0):.3f}%). Backtest and paper results are too "
                    "optimistic; consider raising the slippage setting."),
    }
