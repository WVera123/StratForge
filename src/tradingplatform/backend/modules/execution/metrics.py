from __future__ import annotations

import math
from typing import Iterable

import pandas as pd

# Crypto trades 24/7, so a year has 365 full days of candles.
SECONDS_PER_YEAR = 365 * 24 * 60 * 60
TIMEFRAME_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3_600, "4h": 14_400, "1d": 86_400}


def periods_per_year(timeframe: str | None = None, timestamps: Iterable | None = None) -> float:
    # Number of return periods in a year.
    #
    # Uses the timeframe when it is known; otherwise the median spacing of the
    # timestamps (robust against a few missing candles). Falls back to daily.
    if timeframe in TIMEFRAME_SECONDS:
        return SECONDS_PER_YEAR / TIMEFRAME_SECONDS[timeframe]

    if timestamps is not None:
        series = pd.to_datetime(pd.Series(list(timestamps)), utc=True, errors="coerce").dropna()
        if len(series) > 1:
            seconds = series.sort_values().diff().dt.total_seconds()
            median = seconds[seconds > 0].median()
            if median and math.isfinite(median):
                return SECONDS_PER_YEAR / float(median)

    return 365.0


def annualized_sharpe(returns: Iterable[float], per_year: float) -> float:
    # Sharpe ratio (risk-free rate 0) of per-period returns, annualised with
    # sqrt(periods per year). Sample standard deviation (ddof=1).
    values = [float(r) for r in returns if r is not None and math.isfinite(float(r))]
    if len(values) < 2 or per_year <= 0:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    std = math.sqrt(variance)
    if std <= 0:
        return 0.0
    return (mean / std) * math.sqrt(per_year)


EXIT_REASON_BUCKETS = ("rule_sell", "target", "stop", "time", "force_close")


def exit_reason_bucket(reason) -> str:
    # Groups a raw exit reason (signal) into the buckets the frontend shows.
    # Rule-based strategies only have buy/sell rules, so apart from a forced
    # close every exit lands in rule_sell.
    reason = str(reason or "").lower()
    if "stop" in reason:
        return "stop"
    if any(token in reason for token in ("target", "reversion", "mean")):
        return "target"
    if "time" in reason:
        return "time"
    if any(token in reason for token in ("manual", "force", "close", "liquidat", "ruin", "emergency")):
        return "force_close"
    return "rule_sell"


def count_exit_reasons(reasons: Iterable) -> dict[str, int]:
    counts = dict.fromkeys(EXIT_REASON_BUCKETS, 0)
    for reason in reasons:
        counts[exit_reason_bucket(reason)] += 1
    return counts
