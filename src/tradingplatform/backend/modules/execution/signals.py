# One place that runs a strategy and interprets its signals.
#
# Used by the backtest, by paper and live trading sessions and by the session
# chart, so all of them see exactly the same signals for the same candles.
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from modules.strategy.schemas.strategy import StrategyPrinciple
from strategies.strategy_factory import StrategyFactory

TIMEFRAME_DELTAS = {
    "1m": timedelta(minutes=1),
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "4h": timedelta(hours=4),
    "1d": timedelta(days=1),
}

OHLCV = ["open", "high", "low", "close", "volume"]


def as_principle(principle) -> StrategyPrinciple:
    return principle if isinstance(principle, StrategyPrinciple) else StrategyPrinciple(principle)


def warmup_candles_for_lookback(lookback: int) -> int:
    # Candles loaded before the first traded candle so indicators are initialised.
    return max(50, int(lookback or 0) * 3)


def warmup_candles(parameters) -> int:
    return warmup_candles_for_lookback(StrategyFactory.get_max_lookback(parameters))


def warmup_start(start: datetime, timeframe: str, parameters) -> datetime:
    return start - TIMEFRAME_DELTAS[timeframe] * warmup_candles(parameters)


def candles_to_frame(rows) -> pd.DataFrame:
    # Normalise repository rows (list of dicts or a DataFrame) into a clean,
    # sorted OHLCV frame.
    if rows is None or len(rows) == 0:
        return pd.DataFrame(columns=["timestamp", *OHLCV])

    frame = rows.copy() if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)

    for column in OHLCV:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    return (
        frame.dropna(subset=["timestamp", *OHLCV])
        .sort_values("timestamp")
        .drop_duplicates(subset=["timestamp"], keep="last")
        .reset_index(drop=True)
    )


def pair_frame(frame_a: pd.DataFrame, frame_b: pd.DataFrame) -> pd.DataFrame:
    # Align two instruments on timestamp (closes for the strategy, opens for execution).
    if frame_a.empty or frame_b.empty:
        return pd.DataFrame(columns=["timestamp", "open_a", "close_a", "open_b", "close_b"])

    merged = pd.merge(
        frame_a[["timestamp", "open", "close"]],
        frame_b[["timestamp", "open", "close"]],
        on="timestamp",
        how="inner",
        suffixes=("_a", "_b"),
    )
    return merged.dropna().sort_values("timestamp").reset_index(drop=True)


def run_strategy(principle, parameters, frame: pd.DataFrame):
    # Run the strategy on a prepared frame.
    #
    # Single asset: frame has OHLCV columns.
    # Pairs: frame comes from pair_frame().
    # Returns (result_frame, hedge_ratio, intercept); hedge_ratio/intercept are
    # None for single-asset strategies.
    principle = as_principle(principle)
    strategy = StrategyFactory.get_strategy(principle)
    result = strategy.run(frame, parameters)

    if isinstance(result, tuple):
        result, hedge_ratio, intercept = result
        return result, hedge_ratio, intercept

    return result, None, None


def signal_to_target(principle, signal, current: int | None = None) -> int | None:
    # Map one strategy signal to a target position (1 long, -1 short, 0 flat).
    #
    # Returns `current` (or None when not given) for signals that do not
    # change the position, such as "hold".
    principle = as_principle(principle)
    signal = str(signal or "hold").strip().lower()

    if principle == StrategyPrinciple.RULE_BASED:
        if signal == "buy":
            return 1
        if signal == "sell" or signal.startswith("exit"):
            return 0
        return current

    if signal in {"long", "buy"}:
        return 1
    if signal == "short":
        return -1
    if signal.startswith("exit") or signal == "sell":
        return 0
    return current


def target_states(result: pd.DataFrame, principle, start: datetime | None) -> tuple[np.ndarray, list]:
    # Desired position after each candle, from the candles at/after `start`.
    #
    # Signals before `start` (warmup) are ignored; "hold" keeps the previous
    # state. Returns (states, signal that set each state).
    principle = as_principle(principle)
    timestamps = pd.to_datetime(result["timestamp"], utc=True)
    signals = result["signal"] if "signal" in result else pd.Series("hold", index=result.index)
    start_ts = pd.Timestamp(start) if start is not None else None

    states = np.zeros(len(result), dtype=int)
    sources: list = [None] * len(result)
    state, source = 0, None

    for i, (timestamp, raw) in enumerate(zip(timestamps, signals)):
        if start_ts is None or timestamp >= start_ts:
            new_state = signal_to_target(principle, raw, state)
            if new_state != state:
                state = new_state
                source = str(raw).strip().lower()
        states[i] = state
        sources[i] = source

    return states, sources


def state_to_signal(state: int, source: str | None, principle) -> str:
    principle = as_principle(principle)
    if state == 1:
        return "buy" if principle == StrategyPrinciple.RULE_BASED else "long"
    if state == -1:
        return "short"
    return source if source and source not in {"buy", "long", "short"} else "exit_sync"
