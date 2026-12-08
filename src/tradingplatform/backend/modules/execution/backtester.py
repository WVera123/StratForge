# Event-driven backtester.
#
# Every candle is processed as two market events, in time order:
#
#     BarOpen(t)   -> pending orders from the previous candle are filled at the
#                     open of candle t (FillEvent)
#     BarClose(t)  -> the portfolio is marked to market at the close; the
#                     strategy reads its signal for candle t (SignalEvent) and
#                     the portfolio turns a change of target into an OrderEvent
#                     that waits for the next BarOpen
#
# This is the same sequence as live paper trading: the strategy decides on a
# closed candle and the order is executed at the start of the next candle,
# through the same Portfolio and fill model. The only difference is the price
# source: the backtest has no historical order book, so it fills at the candle
# open (plus slippage); paper trading fills at the live best bid/ask.
#
# The strategy signal for candle t is read from a signal series computed once
# up front. That is equivalent to recomputing the strategy on every event
# because all strategies only use data up to and including candle t
# (verified by tests/test_execution.py::test_strategies_are_causal).
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd

from modules.execution.models import CostModel, Fill
from modules.execution.portfolio import Portfolio
from modules.execution.signals import as_principle, target_states
from modules.strategy.schemas.strategy import StrategyPrinciple

INSTRUMENT_A = 1
INSTRUMENT_B = 2


# ------------------------------------------------------------------- events
@dataclass
class BarOpen:
    index: int


@dataclass
class BarClose:
    index: int


@dataclass
class SignalEvent:
    index: int
    target: int
    signal: str
    hedge_ratio: float | None = None


@dataclass
class OrderEvent:
    target: int
    signal: str
    hedge_ratio: float | None = None
    created_at: datetime | None = None


@dataclass
class FillEvent:
    fill: Fill


@dataclass
class BacktestRun:
    equity_curve: list[dict] = field(default_factory=list)
    trades: list[dict] = field(default_factory=list)  # legacy trade-log format
    fills: list[Fill] = field(default_factory=list)
    closed_trades: list[dict] = field(default_factory=list)
    active_bars: int = 0
    skipped_orders: int = 0  # opening orders below the exchange minimum

    @property
    def total_fees(self) -> float:
        return sum(f.fee for f in self.fills)

    @property
    def total_slippage_cost(self) -> float:
        return sum(f.slippage_cost for f in self.fills)

    @property
    def total_spread_cost(self) -> float:
        return sum(f.spread_cost for f in self.fills)


def _exit_reason(signal: str, spot: bool) -> str:
    signal = str(signal or "").lower()
    if signal == "force_close":
        return "force_close"
    if spot:
        return "rule"
    if signal.startswith("exit_"):
        return signal.split("_", 1)[1]
    return "target"


class EventDrivenBacktester:
    def __init__(
        self,
        principle,
        costs: CostModel,
        *,
        initial_capital: float = 10_000.0,
        sizing: str = "fixed",
        allocation: float = 1.0,
    ):
        self.principle = as_principle(principle)
        self.costs = costs
        self.initial_capital = float(initial_capital)
        self.sizing = sizing if sizing in {"fixed", "compounding"} else "fixed"
        self.allocation = max(0.0, min(1.0, float(allocation)))
        self.is_pairs = self.principle == StrategyPrinciple.PAIRS_TRADING
        self.is_spot = self.principle == StrategyPrinciple.RULE_BASED

    # ------------------------------------------------------------------ run
    def run(self, result: pd.DataFrame, start: datetime | None = None) -> BacktestRun:
        # `result` is the strategy output (may include warmup candles).
        # Only candles at/after `start` are traded.
        frame = result.copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frame = frame.sort_values("timestamp").reset_index(drop=True)

        states, sources = target_states(frame, self.principle, start)

        if start is not None:
            keep = (frame["timestamp"] >= pd.Timestamp(start)).to_numpy()
            frame = frame[keep].reset_index(drop=True)
            states = states[keep]
            sources = [s for s, k in zip(sources, keep) if k]

        run = BacktestRun()
        if frame.empty:
            return run

        self._prepare_prices(frame)
        self._frame = frame
        self._records = frame.to_dict(orient="records")
        self._states = states
        self._sources = sources
        self._portfolio = Portfolio(self.initial_capital, is_spot=self.is_spot)
        self._pending: OrderEvent | None = None
        self._run = run

        queue: deque = deque()
        last_index = len(self._records) - 1

        for index in range(len(self._records)):
            queue.append(BarOpen(index))
            queue.append(BarClose(index))

            while queue:
                event = queue.popleft()

                if isinstance(event, BarOpen):
                    queue.extend(self._on_bar_open(event))
                elif isinstance(event, FillEvent):
                    run.fills.append(event.fill)
                elif isinstance(event, BarClose):
                    queue.extend(self._on_bar_close(event, is_last=index == last_index))
                elif isinstance(event, SignalEvent):
                    self._on_signal(event)

        self._force_close()
        run.skipped_orders = self._portfolio.skipped_orders
        run.active_bars = sum(1 for p in run.equity_curve if p.get("position_active"))
        return run

    # -------------------------------------------------------------- helpers
    def _prepare_prices(self, frame: pd.DataFrame) -> None:
        if self.is_pairs:
            for leg in ("a", "b"):
                if f"open_{leg}" not in frame:
                    frame[f"open_{leg}"] = frame[f"close_{leg}"]
                frame[f"open_{leg}"] = pd.to_numeric(frame[f"open_{leg}"], errors="coerce").fillna(frame[f"close_{leg}"])
        elif "open" not in frame:
            frame["open"] = frame["close"]

    def _prices(self, record: dict, column: str) -> dict[int, float]:
        if self.is_pairs:
            return {
                INSTRUMENT_A: float(record[f"{column}_a"]),
                INSTRUMENT_B: float(record[f"{column}_b"]),
            }
        return {INSTRUMENT_A: float(record[column])}

    def _direction(self) -> int:
        return self._portfolio.position(INSTRUMENT_A).direction

    def _hedge_ratio(self, record: dict) -> float:
        value = record.get("hedge_ratio")
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = float("nan")
        return value if np.isfinite(value) and value != 0 else 1.0

    # --------------------------------------------------------------- events
    def _on_bar_open(self, event: BarOpen) -> list:
        if self._pending is None:
            return []

        order = self._pending
        self._pending = None
        record = self._records[event.index]
        prices = self._prices(record, "open")
        return [FillEvent(f) for f in self._execute(order, prices, record["timestamp"])]

    def _on_bar_close(self, event: BarClose, is_last: bool) -> list:
        record = self._records[event.index]
        self._portfolio.mark(self._prices(record, "close"))
        self._record_equity(record)

        if is_last:
            return []  # no next candle to execute on

        target = int(self._states[event.index])
        if target == self._direction():
            return []

        return [SignalEvent(
            index=event.index,
            target=target,
            signal=self._sources[event.index] or "exit_sync",
            hedge_ratio=self._hedge_ratio(record) if self.is_pairs else None,
        )]

    def _on_signal(self, event: SignalEvent) -> None:
        # Execution happens at the next bar open (no lookahead).
        self._pending = OrderEvent(
            target=event.target,
            signal=event.signal,
            hedge_ratio=event.hedge_ratio,
            created_at=self._records[event.index]["timestamp"],
        )

    # ------------------------------------------------------------ execution
    def _execute(self, order: OrderEvent, prices: dict[int, float], timestamp) -> list[Fill]:
        before = {iid: p.quantity for iid, p in self._portfolio.positions.items()}

        if self.is_pairs:
            fills, trades = self._portfolio.rebalance_pair(
                instrument1=INSTRUMENT_A,
                instrument2=INSTRUMENT_B,
                target=order.target,
                price1=prices[INSTRUMENT_A],
                price2=prices[INSTRUMENT_B],
                hedge_ratio=order.hedge_ratio or 1.0,
                timestamp=timestamp,
                signal=order.signal,
                costs=self.costs,
                allocation_fraction=self.allocation,
                sizing=self.sizing,
            )
        else:
            fills, trades = self._portfolio.rebalance(
                instrument_id=INSTRUMENT_A,
                target=order.target,
                reference_price=prices[INSTRUMENT_A],
                timestamp=timestamp,
                signal=order.signal,
                costs=self.costs,
                allocation_fraction=self.allocation,
                sizing=self.sizing,
            )

        self._run.closed_trades.extend(trades)
        self._run.trades.extend(self._legacy_records(fills, trades, before, order))
        return fills

    def _force_close(self) -> None:
        if not self._portfolio.has_open_position() or not self._records:
            return

        record = self._records[-1]
        prices = self._prices(record, "close")
        order = OrderEvent(target=0, signal="force_close")
        fills = self._execute(order, prices, record["timestamp"])
        self._run.fills.extend(fills)

        if self._run.equity_curve:
            point = self._run.equity_curve[-1]
            point["equity"] = float(self._portfolio.equity())
            point["position_active"] = False
            point["position_percentage"] = 0.0

    def _record_equity(self, record: dict) -> None:
        point = {
            "timestamp": pd.Timestamp(record["timestamp"]).isoformat(),
            "equity": float(self._portfolio.equity()),
            "position_active": bool(self._portfolio.has_open_position()),
            "position_percentage": float(self._portfolio.exposure_percentage()),
        }
        if self.is_pairs:
            point["price_a"] = float(record["close_a"])
            point["price_b"] = float(record["close_b"])
        else:
            point["price"] = float(record["close"])
        self._run.equity_curve.append(point)

    # ---------------------------------------- legacy trade-log (frontend) format
    def _legacy_records(self, fills, trades, before, order) -> list[dict]:
        if not fills:
            return []

        timestamp = pd.Timestamp(fills[0].timestamp).isoformat()
        equity_after = float(self._portfolio.equity())
        closes, opens = [], []
        seen: set[int] = set()

        for fill in fills:
            first_for_instrument = fill.instrument_id not in seen
            seen.add(fill.instrument_id)
            was_open = abs(before.get(fill.instrument_id, 0.0)) > 1e-12
            (closes if (first_for_instrument and was_open) else opens).append(fill)

        def leg(fills_, instrument_id):
            return next((f for f in fills_ if f.instrument_id == instrument_id), None)

        def cost_fields(fills_):
            return {
                "fees": float(sum(f.fee for f in fills_)),
                "slippage_cost": float(sum(f.slippage_cost for f in fills_)),
                "price_source": fills_[0].price_source,
                "reference_price": float(fills_[0].reference_price),
            }

        records = []
        net_pnl = float(sum(t["net_pnl"] for t in trades))
        reason = _exit_reason(order.signal, self.is_spot)

        if closes:
            a = leg(closes, INSTRUMENT_A)
            old_a = before.get(INSTRUMENT_A, 0.0)

            if self.is_spot:
                records.append({
                    "timestamp": timestamp,
                    "action": "sell",
                    "price": float(a.price),
                    "quantity": float(a.quantity),
                    "quantity_before": float(abs(old_a)),
                    "value": float(a.price * a.quantity),
                    "percentage": 100.0,
                    "pnl": net_pnl,
                    "position_percentage": 0.0,
                    "equity_after": equity_after,
                    "position_status": "Flat (Cash)",
                    "exit_reason": reason,
                    **cost_fields(closes),
                })
            else:
                record = {
                    "timestamp": timestamp,
                    "action": "exit",
                    "exit_reason": reason,
                    "price": float(a.price) if a else None,
                    "quantity": float(old_a),
                    "pnl": net_pnl,
                    "equity_after": equity_after,
                    "position_percentage": 0.0,
                    **cost_fields(closes),
                }
                if self.is_pairs:
                    b = leg(closes, INSTRUMENT_B)
                    record["price_b"] = float(b.price) if b else None
                    record["quantity_b"] = float(before.get(INSTRUMENT_B, 0.0))
                records.append(record)

        if opens:
            a = leg(opens, INSTRUMENT_A)
            position_percentage = float(self._portfolio.exposure_percentage())

            if self.is_spot:
                records.append({
                    "timestamp": timestamp,
                    "action": "buy",
                    "price": float(a.price),
                    "quantity": float(a.quantity),
                    "value": float(a.price * a.quantity),
                    "percentage": 100.0,
                    "pnl": 0.0,
                    "position_percentage": position_percentage,
                    "equity_after": equity_after,
                    "position_status": "Active",
                    "exit_reason": None,
                    **cost_fields(opens),
                })
            else:
                record = {
                    "timestamp": timestamp,
                    "action": "long" if order.target > 0 else "short",
                    "price": float(a.price) if a else None,
                    "quantity": float(self._portfolio.position(INSTRUMENT_A).quantity),
                    "pnl": 0.0,
                    "equity_after": equity_after,
                    "position_percentage": position_percentage,
                    **cost_fields(opens),
                }
                if self.is_pairs:
                    b = leg(opens, INSTRUMENT_B)
                    record["price_b"] = float(b.price) if b else None
                    record["quantity_b"] = float(self._portfolio.position(INSTRUMENT_B).quantity)
                records.append(record)

        return records
