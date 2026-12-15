from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd

from modules.execution.costs import cost_summary, margin_fees_of_trades, order_spread_cost
from modules.execution.order_limits import NO_LIMITS, quote_asset_for, resolve_order_limits
from modules.execution.metrics import annualized_sharpe, periods_per_year
from modules.execution.models import Fill
from modules.execution.portfolio import Portfolio


TIMEFRAME_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def _number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (TypeError, ValueError):
        return default


def _utc(value: Any) -> datetime:
    result = pd.Timestamp(value).to_pydatetime()
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def executed_quantity(order: dict) -> float:
    # The part of an order that Kraken really executed. A live order that is
    # canceled or expires after a partial fill keeps that part, so it counts
    # in the equity curve and the costs. A simulated order is filled in full.
    filled = abs(_number(order.get("filled_quantity")))
    if filled > 0:
        return filled
    if str(order.get("status", "filled")).lower() == "filled":
        return abs(_number(order.get("quantity")))
    return 0.0


class SessionAnalytics:
    def __init__(self, repository, market_data_repository):
        self.repository = repository
        self.market_data_repository = market_data_repository

    def _all_orders(self, session_id: int) -> list[dict]:
        method = getattr(self.repository, "get_all_session_orders", None)
        if method:
            return method(session_id)
        # Compatibility fallback. The production repository should implement the unbounded method below; the large limit avoids the old 200-row cap.
        return self.repository.list_orders(session_id, limit=1_000_000)

    def _all_trades(self, session_id: int) -> list[dict]:
        method = getattr(self.repository, "get_all_session_trades", None)
        if method:
            return method(session_id)
        return self.repository.list_trades(session_id, limit=1_000_000)

    def _load_candles(self, instrument_id: int, timeframe: str,
                      start: datetime, end: datetime) -> list[dict]:
        rows = self.market_data_repository.get_market_data_one_currency(
            crypto=int(instrument_id), timeframe=timeframe,
            start_date=start, end_date=end,
        )
        # Candles are stored by open time, but the close price is only known
        # when the candle closes. The engine stamps fills and marks with that
        # close time, so the replay does the same. A candle that has not
        # closed yet is skipped: its "close" is only the latest price.
        duration = timedelta(minutes=TIMEFRAME_MINUTES.get(timeframe, 1))
        result = []
        for row in rows or []:
            timestamp = _utc(row["timestamp"]) + duration
            close = _number(row.get("close"), float("nan"))
            if math.isfinite(close) and close > 0 and start <= timestamp <= end:
                result.append({"timestamp": timestamp, "close": close})
        result.sort(key=lambda item: item["timestamp"])
        return result

    @staticmethod
    def _order_to_fill(order: dict) -> Fill | None:
        side = str(order.get("side", "")).lower()
        quantity = executed_quantity(order)
        price = _number(order.get("fill_price"))
        if side not in {"buy", "sell"} or quantity <= 0 or price <= 0:
            return None
        return Fill(
            instrument_id=int(order["instrument_id"]),
            side=side,
            quantity=quantity,
            price=price,
            reference_price=_number(order.get("reference_price"), price),
            fee=max(0.0, _number(order.get("fee"))),
            timestamp=_utc(order["candle_timestamp"]),
            signal=str(order.get("signal") or ""),
            slippage_cost=_number(order.get("slippage")),
        )

    @staticmethod
    def _equity_point(timestamp: datetime, portfolio: Portfolio) -> dict:
        snapshot = portfolio.snapshot()
        return {
            "timestamp": _iso(timestamp),
            "equity": snapshot["equity"],
            "cash": snapshot["cash"],
            "realized_pnl": snapshot["realized_pnl"],
            "unrealized_pnl": snapshot["unrealized_pnl"],
            "gross_unrealized_pnl": snapshot["gross_unrealized_pnl"],
            "has_open_position": snapshot["has_open_position"],
        }

    def build_equity_curve(self, session: dict, orders: list[dict]) -> list[dict]:
        created_at = session.get("created_at")
        if not created_at:
            return []
        start = _utc(created_at)
        stopped_at = session.get("stopped_at")
        end = _utc(stopped_at) if stopped_at else datetime.now(timezone.utc)
        if end < start:
            end = start

        timeframe = str(session.get("timeframe", "1m"))
        instrument_ids = [int(session["instrument_id"])]
        if session.get("instrument2_id") is not None:
            instrument_ids.append(int(session["instrument2_id"]))

        candles_by_instrument = {
            instrument_id: self._load_candles(instrument_id, timeframe, start, end)
            for instrument_id in instrument_ids
        }

        candle_by_time: dict[datetime, dict[int, float]] = defaultdict(dict)
        for instrument_id, candles in candles_by_instrument.items():
            for candle in candles:
                candle_by_time[candle["timestamp"]][instrument_id] = candle["close"]

        normalized_orders = []
        for order in orders:
            if executed_quantity(order) <= 0:
                continue
            ts = order.get("candle_timestamp")
            if not ts:
                continue
            timestamp = _utc(ts)
            if start <= timestamp <= end:
                normalized_orders.append((timestamp, int(order.get("id", 0)), order))
        normalized_orders.sort(key=lambda item: (item[0], item[1]))

        timeline = {start, end}
        timeline.update(candle_by_time.keys())
        timeline.update(item[0] for item in normalized_orders)
        timeline = sorted(t for t in timeline if start <= t <= end)

        is_spot = str(session.get("principle", "")) == "rule_based"
        initial = _number(session.get("initial_capital"))

        # Replay the stored fills through the shared Portfolio: the same
        # accounting that produced them (and that the backtest uses).
        # The stored fees of a closed short already hold its margin fees, so
        # the rates are only used for the fees an open short has built up.
        portfolio = Portfolio(initial, is_spot=is_spot, margin_rates=self._margin_rates(instrument_ids))
        order_index = 0
        points = []

        for timestamp in timeline:
            # Apply actual fills at their recorded candle timestamp, preserving insertion order for same-candle close-then-reopen reversals.
            while order_index < len(normalized_orders) and normalized_orders[order_index][0] <= timestamp:
                fill = self._order_to_fill(normalized_orders[order_index][2])
                if fill is not None:
                    portfolio.apply_fill(fill)
                order_index += 1

            portfolio.mark(candle_by_time.get(timestamp, {}), timestamp)
            points.append(self._equity_point(timestamp, portfolio))

        if not points:
            points = [self._equity_point(start, Portfolio(initial, is_spot=is_spot))]

        peak = initial
        for point in points:
            peak = max(peak, _number(point["equity"]))
            point["peak_equity"] = peak
            point["drawdown_percentage"] = (
                max(0.0, (peak - _number(point["equity"])) / peak * 100.0)
                if peak > 0 else 0.0
            )
        return points

    @staticmethod
    def calculate_metrics(session: dict, equity_curve: list[dict],
                          orders: list[dict], trades: list[dict], margin_fees: float = 0.0) -> dict:
        initial = _number(session.get("initial_capital"))
        final_equity = _number(equity_curve[-1].get("equity")) if equity_curve else initial
        total_net_profit = final_equity - initial
        returns = []
        for previous, current in zip(equity_curve, equity_curve[1:]):
            previous_equity = _number(previous.get("equity"))
            current_equity = _number(current.get("equity"))
            if previous_equity > 0:
                returns.append(current_equity / previous_equity - 1.0)

        # Same calculation as the backtest: sample standard deviation,
        # annualised with the number of candles per year for the timeframe.
        sharpe = annualized_sharpe(returns, periods_per_year(session.get("timeframe")))

        closed_trades = [t for t in trades if t.get("net_pnl") is not None]
        pnls = [_number(t.get("net_pnl")) for t in closed_trades]
        wins = [value for value in pnls if value > 0]
        losses = [value for value in pnls if value < 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        max_drawdown = max((_number(p.get("drawdown_percentage")) for p in equity_curve), default=0.0)

        avg_trade_returns = []
        for trade in closed_trades:
            exit_value = trade.get("exit_timestamp")
            if not exit_value:
                continue
            exit_timestamp = _utc(exit_value)
            equity_before = initial
            for point in equity_curve:
                point_timestamp = _utc(point["timestamp"])
                if point_timestamp < exit_timestamp:
                    equity_before = _number(point.get("equity"), equity_before)
                else:
                    break
            if equity_before > 0:
                avg_trade_returns.append(_number(trade.get("net_pnl")) / equity_before * 100.0)

        exit_reasons = {"rule_sell": 0, "target": 0, "stop": 0, "time": 0, "force_close": 0}
        for trade in closed_trades:
            reason = str(trade.get("exit_reason") or "").lower()
            if "stop" in reason:
                exit_reasons["stop"] += 1
            elif "target" in reason or "reversion" in reason:
                exit_reasons["target"] += 1
            elif "time" in reason:
                exit_reasons["time"] += 1
            elif any(token in reason for token in ("manual", "force", "close", "liquidat")):
                exit_reasons["force_close"] += 1
            elif "sell" in reason or "rule" in reason:
                exit_reasons["rule_sell"] += 1
            else:
                exit_reasons["rule_sell"] += 1

        filled_orders = [o for o in orders if executed_quantity(o) > 0]
        total_fees = sum(max(0.0, _number(o.get("fee"))) for o in filled_orders)
        total_slippage = sum(max(0.0, _number(o.get("slippage"))) for o in filled_orders)
        exposure_periods = sum(1 for p in equity_curve if p.get("has_open_position"))
        total_periods = len(equity_curve)
        exposure = exposure_periods / total_periods * 100.0 if total_periods else 0.0
        total_spread = sum(order_spread_cost(o) for o in filled_orders)
        settings = session.get("settings") or {}
        if not isinstance(settings, dict):
            settings = {}
        start = session.get("created_at")
        end = session.get("stopped_at") or (equity_curve[-1].get("timestamp") if equity_curve else None)
        costs = cost_summary(
            net_result=total_net_profit,
            fees=total_fees,
            slippage=total_slippage,
            spread=total_spread,
            closed_trades=closed_trades,
            initial_capital=initial,
            start=start,
            end=end,
            taker_fee_rate=_number(settings.get("takerFee", settings.get("taker_fee"))) / 100.0,
            slippage_rate=_number(settings.get("slippage")) / 100.0,
            spread_rate=_number(settings.get("spread")) / 100.0,
            margin_fees=margin_fees,
        )
        net_realized = sum(pnls)
        net_unrealized = _number(equity_curve[-1].get("unrealized_pnl")) if equity_curve else 0.0

        return {
            "total_return_percentage": ((final_equity - initial) / initial * 100.0) if initial > 0 else None,
            "total_return_abs": total_net_profit,
            "total_net_profit": total_net_profit,
            "max_drawdown_percentage": max_drawdown,
            "profit_factor": (gross_profit / gross_loss if gross_loss > 0 else (None if gross_profit > 0 else 0.0)) if pnls else None,
            "sharpe_ratio": sharpe,
            "win_rate": len(wins) / len(pnls) * 100.0 if pnls else None,
            "number_of_trades": len(pnls),
            "avg_trade_return_percentage": sum(avg_trade_returns) / len(avg_trade_returns) if avg_trade_returns else None,
            "avg_win": sum(wins) / len(wins) if wins else None,
            "avg_loss": abs(sum(losses) / len(losses)) if losses else None,
            "market_exposure_percentage": exposure,
            "total_fees": total_fees,
            "total_slippage": total_slippage,
            "total_spread_cost": total_spread,
            "cost_summary": costs,
            "exit_reasons": exit_reasons,
            "net_realized_pnl": net_realized,
            "net_unrealized_pnl": net_unrealized,
            "gross_profit": gross_profit,
            "gross_loss": gross_loss,
            "currency": "USD",
        }

    def _margin_rates(self, instrument_ids: list[int]) -> dict[int, tuple[float, float]]:
        limits = resolve_order_limits(instrument_ids, getattr(self.market_data_repository, "get_currencies", None))
        return {i: (limit.margin_open_rate, limit.margin_rollover_rate) for i, limit in limits.items()}

    def _margin_fees(self, session: dict, closed_trades: list[dict]) -> float:
        # The opening and rollover fees of the closed shorts (6.2.2). They are
        # already part of the order fees; this shows them separately.
        if str(session.get("principle", "")) == "rule_based":
            return 0.0
        instruments = [session.get("instrument_id"), session.get("instrument2_id")]
        limits = resolve_order_limits(
            [i for i in instruments if i is not None],
            getattr(self.market_data_repository, "get_currencies", None),
        )
        return margin_fees_of_trades(
            closed_trades, lambda instrument_id: limits.get(int(instrument_id or 0), NO_LIMITS),
        )

    def build(self, session: dict) -> dict:
        orders = self._all_orders(int(session["id"]))
        trades = self._all_trades(int(session["id"]))
        curve = self.build_equity_curve(session, orders)
        closed = [t for t in trades if t.get("net_pnl") is not None]
        metrics = self.calculate_metrics(session, curve, orders, trades, self._margin_fees(session, closed))
        metrics["currency"] = quote_asset_for(
            session.get("instrument_id"), getattr(self.market_data_repository, "get_currencies", None),
        )
        return {
            "performance": metrics,
            "equity_curve": curve,
            "analytics_updated_at": _iso(datetime.now(timezone.utc)),
        }
