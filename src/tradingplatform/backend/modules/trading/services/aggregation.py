# Aggregation helpers for independent trading sessions.
#This module does not mutate sessions. Each session keeps its own initial_capital,
# cash, positions, orders and trades; only the portfolio response is aggregated.

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from modules.execution.order_limits import quote_asset_for


def _number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if result == result else default  # reject NaN
    except (TypeError, ValueError):
        return default


def calculate_session_metrics(session: dict[str, Any], trades: list[dict[str, Any]]) -> dict[str, Any]:
    #Calculate metrics from closed trades and the session's current equity.

    #Sharpe is deliberately None: a valid Sharpe ratio needs a dated periodic
    #equity/return series, which the current trading_trades schema does not store.
    #Drawdown is calculated on the realised closed-trade equity path; it does
    #not pretend to include intratrade mark-to-market drawdown.

    pnl_values: list[float] = []
    for trade in trades:
        raw = trade.get("net_pnl", trade.get("pnl", trade.get("realized_pnl", trade.get("realised_pnl"))))
        if raw is not None:
            pnl_values.append(_number(raw))

    winners = [p for p in pnl_values if p > 0]
    losers = [p for p in pnl_values if p < 0]
    initial = _number(session.get("initial_capital"))
    equity = _number(session.get("equity"), _number(session.get("cash"), initial))

    peak = initial
    realised_curve = initial
    max_drawdown = 0.0
    for pnl in pnl_values:
        realised_curve += pnl
        peak = max(peak, realised_curve)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - realised_curve) / peak * 100.0)

    gross_profit = sum(winners)
    gross_loss = abs(sum(losers))
    return {
        "total_return_percentage": ((equity - initial) / initial * 100.0) if initial > 0 else None,
        "win_rate": (len(winners) / len(pnl_values) * 100.0) if pnl_values else None,
        "max_drawdown_percentage": max_drawdown if pnl_values else None,
        "number_of_trades": len(pnl_values),
        "profit_factor": ((gross_profit / gross_loss) if gross_loss > 0 else (None if gross_profit > 0 else 0.0)) if pnl_values else None,
        "sharpe_ratio": None,
        "net_realized_pnl": sum(pnl_values),
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
    }


ACTIVE_STATUSES = {"running", "paused"}


def _money_totals() -> dict[str, float]:
    return {"initial_capital": 0.0, "cash": 0.0, "equity": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0}


def _finish_money_totals(totals: dict[str, Any]) -> None:
    initial_total = totals["initial_capital"]
    totals["available_balance"] = totals["cash"]
    totals["total_return_percentage"] = (
        (totals["equity"] - initial_total) / initial_total * 100.0
        if initial_total > 0 else 0.0
    )


def build_portfolio_summary(
    sessions: list[dict[str, Any]],
    repository,
    currencies_fn: Callable[[], list[dict]] | None = None,
) -> dict[str, Any]:
    # Combine the user's sessions while retaining per-session breakdowns.
    # Only active (running or paused) sessions count towards the portfolio totals;
    # a stopped session keeps its frozen result but no longer holds capital.
    # A session holds money in the quote currency of its pair (USD or EUR).
    # Amounts in different currencies are never added up: by_currency has the
    # totals per currency, and the top-level totals only when there is one.
    result_sessions: list[dict[str, Any]] = []
    totals = {
        **_money_totals(),
        "number_of_sessions": len(sessions),
        "active_sessions": 0,
        "running_sessions": 0,
        "paused_sessions": 0,
        "stopped_sessions": 0,
    }
    by_currency: dict[str, dict[str, Any]] = {}

    for raw_session in sessions:
        session = dict(raw_session)
        session_id = int(session["id"])
        trades = repository.list_trades(session_id)
        metrics = calculate_session_metrics(session, trades)
        initial = _number(session.get("initial_capital"))
        cash = _number(session.get("cash"))
        equity = _number(session.get("equity"), cash)
        realised = _number(session.get("realized_pnl", session.get("realised_pnl")))
        unrealised = _number(session.get("unrealized_pnl", session.get("unrealised_pnl")))

        currency = quote_asset_for(session.get("instrument_id"), currencies_fn)
        session["currency"] = currency

        status = str(session.get("status", "")).lower()
        if status in ACTIVE_STATUSES:
            totals["active_sessions"] += 1
            group = by_currency.setdefault(currency, {**_money_totals(), "currency": currency, "active_sessions": 0})
            group["active_sessions"] += 1
            for target in (totals, group):
                target["initial_capital"] += initial
                target["cash"] += cash
                target["equity"] += equity
                target["realized_pnl"] += realised
                target["unrealized_pnl"] += unrealised
        if status == "running":
            totals["running_sessions"] += 1
        elif status == "paused":
            totals["paused_sessions"] += 1
        elif status == "stopped":
            totals["stopped_sessions"] += 1

        result_sessions.append({**session, "metrics": metrics})

    _finish_money_totals(totals)
    for group in by_currency.values():
        _finish_money_totals(group)
    totals["by_currency"] = list(by_currency.values())
    if len(by_currency) > 1:
        totals["currency"] = None
    else:
        totals["currency"] = next(iter(by_currency), "USD")
    return {
        "portfolio": totals,
        "sessions": result_sessions,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
