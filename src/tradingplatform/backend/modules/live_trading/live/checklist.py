# What the user sees before going live (research document 6.5.1 and 6.5.6):
# the costs at the user's own fee tier and the checklist of RISK-15 and
# RISK-16. None of the criteria blocks a start; a criterion that is not met
# must be confirmed explicitly.
from datetime import datetime, timezone

from modules.live_trading import config

MIN_PAPER_DAYS = 14
DRAWDOWN_FACTOR = 1.5

# The paper trades criterion is confirmed with acknowledge_few_paper_trades,
# like in the Proof of Concept; the others with acknowledged_checklist.
PAPER_TRADES = "paper_trades"
PAPER_DAYS = "paper_days"
PAPER_NET_RESULT = "paper_net_result"
PAPER_DRAWDOWN = "paper_drawdown"
KRAKEN_FUNDS = "kraken_funds"


def round_trip_costs(taker_fee_pct: float, slippage_pct: float) -> dict:
    # A round trip costs twice the taker fee and twice the slippage; the
    # warning threshold is twice that (6.5.1).
    round_trip = 2 * (float(taker_fee_pct) + float(slippage_pct))
    return {
        "taker_fee_pct": float(taker_fee_pct),
        "slippage_pct": float(slippage_pct),
        "round_trip_cost_pct": round(round_trip, 4),
        "warning_threshold_pct": round(2 * round_trip, 4),
    }


def _utc(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def paper_summary(details: dict | None, now: datetime | None = None) -> dict | None:
    # The figures of the paper session the user goes live from.
    if not details:
        return None
    session = details.get("session") or {}
    performance = details.get("performance") or {}
    start = _utc(session.get("started_at") or session.get("created_at"))
    end = _utc(session.get("stopped_at")) or now or datetime.now(timezone.utc)
    return {
        "session_id": session.get("id"),
        "status": session.get("status"),
        "days": round((end - start).total_seconds() / 86400, 1) if start else None,
        "net_result": performance.get("total_net_profit"),
        "return_pct": performance.get("total_return_percentage"),
        "max_drawdown_pct": performance.get("max_drawdown_percentage"),
        "trades": performance.get("number_of_trades"),
        "win_rate": performance.get("win_rate"),
    }


def build_checklist(
    round_trips: int, paper: dict | None, backtest_drawdown_pct: float | None,
    amount: float | None = None, available_quote: float | None = None,
) -> list[dict]:
    # The label describes what was found, so a criterion that is not met reads
    # as such ("is negative", not "is positive"). The funds item is only added
    # when the amount is known.
    paper = paper or {}
    days = paper.get("days")
    net = paper.get("net_result")
    drawdown = paper.get("max_drawdown_pct")
    backtest = float(backtest_drawdown_pct) if backtest_drawdown_pct is not None else None
    # A drawdown can not exceed 100%, so neither can the limit.
    drawdown_limit = min(DRAWDOWN_FACTOR * backtest, 100.0) if backtest is not None else None

    trades_ok = round_trips >= config.MIN_PAPER_ROUND_TRIPS
    days_ok = days is not None and days >= MIN_PAPER_DAYS
    net_ok = net is not None and float(net) > 0
    drawdown_ok = drawdown is not None and drawdown_limit is not None and float(drawdown) <= drawdown_limit

    if net is None:
        net_label = "Net result in Paper Trading after costs is not available"
    elif net_ok:
        net_label = "Net result in Paper Trading after costs is positive"
    else:
        net_label = "Net result in Paper Trading after costs is not positive"

    if backtest is None:
        drawdown_label = "No backtest to compare the maximum drawdown in Paper Trading with"
    elif drawdown_ok:
        drawdown_label = f"Maximum drawdown in Paper Trading is within {DRAWDOWN_FACTOR:g} x the backtest"
    else:
        drawdown_label = f"Maximum drawdown in Paper Trading is more than {DRAWDOWN_FACTOR:g} x the backtest"

    items = [
        {
            "key": PAPER_TRADES,
            "label": (f"At least {config.MIN_PAPER_ROUND_TRIPS} completed trades in Paper Trading" if trades_ok
                      else f"Fewer than {config.MIN_PAPER_ROUND_TRIPS} completed trades in Paper Trading"),
            "value": round_trips,
            "passed": trades_ok,
        },
        {
            "key": PAPER_DAYS,
            "label": (f"Paper Trading ran for at least {MIN_PAPER_DAYS} days" if days_ok
                      else f"Paper Trading ran for less than {MIN_PAPER_DAYS} days"),
            "value": days,
            "passed": days_ok,
        },
        {"key": PAPER_NET_RESULT, "label": net_label, "value": net, "passed": net_ok},
        {
            "key": PAPER_DRAWDOWN,
            "label": drawdown_label,
            "value": drawdown,
            "backtest": backtest,
            "limit": drawdown_limit,
            "passed": drawdown_ok,
        },
    ]

    if amount is not None:
        funds_ok = available_quote is not None and float(available_quote) >= float(amount)
        items.append({
            "key": KRAKEN_FUNDS,
            "label": ("Enough funds available on your Kraken account" if funds_ok
                      else "Not enough funds available on your Kraken account"),
            "value": available_quote,
            "amount": float(amount),
            "passed": funds_ok,
        })
    return items


def unconfirmed(checklist: list[dict], acknowledge_few_paper_trades: bool, acknowledged: list[str] | None) -> list[str]:
    confirmed = set(acknowledged or [])
    if acknowledge_few_paper_trades:
        confirmed.add(PAPER_TRADES)
    return [item["key"] for item in checklist if not item["passed"] and item["key"] not in confirmed]
