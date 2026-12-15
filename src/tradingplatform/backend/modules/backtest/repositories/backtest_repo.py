from datetime import date
import json
from sqlalchemy import text
from database import engine
import math

from domain_models.backtest_execution import BacktestExecution

class BacktestRepository:
    def _safe_float(self, value):
        if value is None:
            return None
        try:
            val = float(value)
            if math.isnan(val) or math.isinf(val):
                return None
            return val
        except (ValueError, TypeError):
            return None
    
    def save_backtest_execution(
        self, strategy_id: int, crypto1: int, crypto2: int | None, start_time: date,
        end_time: date, parameters: dict, trades: list, initial_capital: float,
        position_sizing: str, position_allocation: float, maker_fee: float,
        taker_fee: float, slippage_rate: float, result_snapshot: dict
    ):
        combined = result_snapshot.get("combined") or {}
        metrics = combined.get("metrics") or {}
        equity_curve = combined.get("equity_curve") or []

        final_capital = None
        if equity_curve:
            final_capital = equity_curve[-1].get("equity")

        if final_capital is None:
            final_capital = initial_capital + float(metrics.get("total_return") or 0)

        query_bt = text("""
            INSERT INTO backtests (
                strategy_id, instrument_id, instrument2_id, start_time, end_time,
                strategy_snapshot, created_at, initial_capital, final_capital,
                total_pnl, win_rate, max_drawdown, profit_factor, sharpe_ratio, trade_count,
                position_sizing, position_allocation, maker_fee, taker_fee,
                slippage_rate, result_snapshot
            )
            VALUES (
                :strategy_id, :crypto1, :crypto2, :start_time, :end_time,
                CAST(:parameters AS jsonb), NOW(), :initial_capital, :final_capital,
                :total_pnl, :win_rate, :max_drawdown, :profit_factor, :sharpe_ratio, :trade_count,
                :position_sizing, :position_allocation, :maker_fee, :taker_fee,
                :slippage_rate, CAST(:result_snapshot AS jsonb)
            )
            RETURNING id
        """)

        with engine.begin() as connection:
            res = connection.execute(query_bt, {
                "strategy_id": strategy_id,
                "crypto1": crypto1,
                "crypto2": crypto2,
                "start_time": start_time,
                "end_time": end_time,
                "parameters": json.dumps({
                    "parameters": parameters,
                    "position_sizing": position_sizing,
                    "position_allocation": position_allocation,
                    "initial_capital": initial_capital,
                    "maker_fee": maker_fee,
                    "taker_fee": taker_fee,
                    "slippage_rate": slippage_rate
                }, default=str),
                "initial_capital": initial_capital,
                "final_capital": final_capital,
                "total_pnl": metrics.get("total_return"),
                "win_rate": metrics.get("win_rate"),
                "max_drawdown": metrics.get("max_drawdown_percentage"),
                
                "profit_factor": self._safe_float(metrics.get("profit_factor")),
                "sharpe_ratio": self._safe_float(metrics.get("sharpe_ratio")),
                
                "trade_count": len(trades or []),
                "position_sizing": position_sizing,
                "position_allocation": position_allocation,
                "maker_fee": maker_fee,
                "taker_fee": taker_fee,
                "slippage_rate": slippage_rate,
                "result_snapshot": json.dumps(result_snapshot, default=str)
            })

            backtest_id = res.fetchone()[0]

            if trades:
                # All trades in one statement: executemany sends one INSERT
                # per row, which took ~100 s for 15k trades of a 1m backtest.
                trade_records = [{
                    "timestamp": trade["timestamp"],
                    "action": trade["action"],
                    "price": self._safe_float(trade.get("price")),
                    "quantity": self._safe_float(trade.get("quantity")),
                    "pnl": self._safe_float(trade.get("pnl")),
                    "fees": self._safe_float(trade.get("fees", 0)),
                    "equity_after": self._safe_float(trade.get("equity_after")),
                } for trade in trades]

                query_trades = text("""
                    INSERT INTO backtest_trades (
                        backtest_id, timestamp, action, price, quantity, pnl, fees, equity_after
                    )
                    SELECT :backtest_id, t.timestamp, t.action, t.price, t.quantity, t.pnl, t.fees, t.equity_after
                    FROM jsonb_to_recordset(CAST(:trades AS jsonb)) AS t(
                        timestamp timestamptz, action varchar, price numeric, quantity numeric,
                        pnl numeric, fees numeric, equity_after numeric
                    )
                """)
                connection.execute(query_trades, {
                    "backtest_id": backtest_id,
                    "trades": json.dumps(trade_records, default=str),
                })

        return backtest_id
    
    def get_backtest_history(self, strategy_id: int | None, user_id: int):
        query = text("""
            SELECT
                b.id,
                b.strategy_id,
                s.title AS strategy_title,
                b.instrument_id,
                i.symbol AS instrument_symbol,
                b.instrument2_id,
                i2.symbol AS instrument2_symbol,
                b.start_time,
                b.end_time,
                b.created_at,
                b.initial_capital,
                b.final_capital,
                b.total_pnl,
                b.win_rate,
                b.max_drawdown,
                b.profit_factor,
                b.sharpe_ratio,
                b.trade_count,
                b.position_sizing,
                b.position_allocation,
                b.maker_fee,
                b.taker_fee,
                b.slippage_rate,
                -- Parameters this run used, so it can be recreated after the
                -- strategy was edited; small, unlike result_snapshot.
                b.strategy_snapshot,
                -- Settings of this run, from its snapshot (the strategy may
                -- have been edited since); only these fields, not the whole
                -- snapshot with its equity curves.
                COALESCE(b.result_snapshot->'combined'->>'timeframe', s.timeframe) AS timeframe,
                b.result_snapshot->'training'->>'end_date' AS train_end_date,
                b.result_snapshot->'testing'->>'start_date' AS test_start_date
            FROM backtests b
            JOIN strategies s ON s.id = b.strategy_id
            JOIN instruments i ON i.id = b.instrument_id
            LEFT JOIN instruments i2 ON i2.id = b.instrument2_id
            WHERE b.strategy_id = :strategy_id AND s.user_id = :user_id
            ORDER BY b.created_at DESC, b.id DESC
        """)

        with engine.connect() as connection:
            rows = connection.execute(
                query,
                {"strategy_id": strategy_id, "user_id": user_id}
            ).mappings().all()

        return [BacktestExecution.from_dict(dict(row)) for row in rows]


    def get_backtest_by_id(self, backtest_id: int, user_id: int):
        query = text("""
            SELECT
                b.id,
                b.strategy_id,
                s.title AS strategy_title,
                b.instrument_id,
                i.symbol AS instrument_symbol,
                b.instrument2_id,
                i2.symbol AS instrument2_symbol,
                b.start_time,
                b.end_time,
                b.created_at,
                b.initial_capital,
                b.final_capital,
                b.total_pnl,
                b.win_rate,
                b.max_drawdown,
                b.profit_factor,
                b.sharpe_ratio,
                b.trade_count,
                b.position_sizing,
                b.position_allocation,
                b.maker_fee,
                b.taker_fee,
                b.slippage_rate,
                b.strategy_snapshot,
                b.result_snapshot
            FROM backtests b
            JOIN strategies s ON s.id = b.strategy_id
            JOIN instruments i ON i.id = b.instrument_id
            LEFT JOIN instruments i2 ON i2.id = b.instrument2_id
            WHERE b.id = :backtest_id AND s.user_id = :user_id
        """)

        with engine.connect() as connection:
            row = connection.execute(
                query,
                {"backtest_id": backtest_id, "user_id": user_id}
            ).mappings().first()

            if row is None:
                return None

            data = dict(row)
            trade_rows = connection.execute(text("""
                SELECT id, backtest_id, timestamp, action, price, quantity, pnl, fees, equity_after
                FROM backtest_trades
                WHERE backtest_id = :backtest_id
                ORDER BY timestamp ASC, id ASC
            """), {"backtest_id": backtest_id}).mappings().all()
            data["trades"] = [dict(trade) for trade in trade_rows]

        return BacktestExecution.from_dict(data)
