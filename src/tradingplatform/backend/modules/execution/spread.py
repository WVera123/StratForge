from __future__ import annotations

import logging
import time
from typing import Callable, Iterable

logger = logging.getLogger(__name__)

# Spread estimate for fills without a live quote (backtests, stale feed).
#
# spread_mode "observed" (default): the median spread recorded from the Kraken
#   ticker feed for that instrument; when nothing has been recorded yet, the
#   fixed spread from the settings is used.
# spread_mode "fixed": always the fixed spread from the settings.
#
# Settings store the fixed spread as a percentage (0.02 = 0.02% = 2 bps).

SPREAD_MODES = ("observed", "fixed")
OBSERVED_LOOKBACK_DAYS = 30
MIN_OBSERVED_MINUTES = 30
_CACHE_SECONDS = 600

_cache: dict[int, tuple[float, dict | None]] = {}


def spread_mode(settings: dict | None) -> str:
    settings = settings or {}
    mode = str(settings.get("spreadMode", settings.get("spread_mode")) or "observed").lower()
    return mode if mode in SPREAD_MODES else "observed"


def fixed_spread_bps(settings: dict | None) -> float:
    settings = settings or {}
    value = settings.get("spread")
    try:
        return max(0.0, float(value)) * 100.0 if value is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _observed(instrument_id: int, estimate_fn: Callable[[int], dict | None]) -> dict | None:
    now = time.monotonic()
    cached = _cache.get(int(instrument_id))
    if cached and now - cached[0] < _CACHE_SECONDS:
        return cached[1]
    try:
        estimate = estimate_fn(int(instrument_id))
    except Exception:
        logger.exception("Could not read the observed spread")
        estimate = None
    if estimate and (estimate.get("minutes") or 0) < MIN_OBSERVED_MINUTES:
        estimate = None
    _cache[int(instrument_id)] = (now, estimate)
    return estimate


def resolve_spreads(
    settings: dict | None,
    instrument_ids: Iterable[int],
    estimate_fn: Callable[[int], dict | None] | None,
) -> tuple[dict[int, float], dict]:
    # Returns ({instrument_id: spread as fraction}, description for metrics).
    mode = spread_mode(settings)
    fixed_bps = fixed_spread_bps(settings)

    rates: dict[int, float] = {}
    details = []
    for instrument_id in instrument_ids:
        if instrument_id is None:
            continue
        bps, source, minutes = fixed_bps, "settings", None
        if mode == "observed" and estimate_fn is not None:
            estimate = _observed(int(instrument_id), estimate_fn)
            if estimate and estimate.get("spread_bps") is not None:
                bps = float(estimate["spread_bps"])
                source = "observed"
                minutes = int(estimate.get("minutes") or 0)
        rates[int(instrument_id)] = bps / 10_000.0
        details.append({
            "instrument_id": int(instrument_id),
            "spread_bps": bps,
            "source": source,
            "observed_minutes": minutes,
        })

    return rates, {"spread_mode": mode, "spreads": details}
