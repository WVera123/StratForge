from datetime import date
import json
from sqlalchemy import text
from database import engine
import math

from domain_models.strategy_entity import StrategyEntity

class StrategyRepository:
    def get_settings(self, user_id: int):
        query = text("SELECT * FROM settings WHERE user_id = :user_id")
        with engine.connect() as connection:
            row = connection.execute(query, {"user_id": user_id}).mappings().first()
        return dict(row) if row else {}

    #Scrub pandas NaN/Infinity values to safely insert into Postgres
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
        
    def create_strategy(self, user_id: int, title: str, crypto1: int, crypto2: int | None, timeframe: str, principle: str, start_date: date, split: float, parameters: dict,
                        position_sizing: str = "fixed", position_allocation: float = 1.0):
        query = text("""
            INSERT INTO strategies (
                user_id, title, instrument_id, instrument2_id, timeframe, principle, start_date, split, parameters,
                position_sizing, position_allocation
            ) VALUES (
                :user_id, :title, :crypto1, :crypto2, :timeframe, :principle, :start_date, :split, CAST(:parameters AS jsonb),
                :position_sizing, :position_allocation
            ) RETURNING id
        """)
        with engine.begin() as connection:
            result = connection.execute(query, {
                "user_id": user_id, "title": title, "crypto1": crypto1, "crypto2": crypto2,
                "timeframe": timeframe, "principle": principle, "start_date": start_date,
                "split": split, "parameters": json.dumps(parameters),
                "position_sizing": position_sizing, "position_allocation": position_allocation,
            })
            row = result.fetchone()
        if row is None:
            raise ValueError(f"Failed to create strategy '{title}'.")
        return self.get_strategy_by_id(row.id)

    def get_session_usage(self, strategy_id: int):
        # Paper and live sessions that run this strategy, per mode and status.
        query = text("""
            SELECT mode, status, COUNT(*) AS count
            FROM trading_sessions
            WHERE strategy_id = :strategy_id
            GROUP BY mode, status
        """)
        with engine.connect() as connection:
            rows = connection.execute(query, {"strategy_id": strategy_id}).mappings().all()
        return [dict(row) for row in rows]

    def delete_strategy(self, strategy_id: int):
        query = text("DELETE FROM backtests WHERE strategy_id = :strategy_id; DELETE FROM strategies WHERE id = :strategy_id RETURNING id")
        with engine.begin() as connection:
            result = connection.execute(query, {"strategy_id": strategy_id})
            row = result.fetchone()
        if row is None:
            raise ValueError(f"Strategy with id {strategy_id} was not found.")
        return {"id": row.id}
        
    def edit_strategy(self, strategy_id: int, user_id: int, title: str, crypto1: int, crypto2: int | None, timeframe: str, principle: str, start_date: date, split: float, parameters: dict,
                        position_sizing: str = "fixed", position_allocation: float = 1.0):
        query = text("""
            UPDATE strategies SET
                user_id = :user_id, title = :title, instrument_id = :crypto1, instrument2_id = :crypto2,
                timeframe = :timeframe, principle = :principle, start_date = :start_date, split = :split,
                parameters = CAST(:parameters AS jsonb), position_sizing = :position_sizing,
                position_allocation = :position_allocation, updated_at = NOW()
            WHERE id = :strategy_id RETURNING id
        """)
        with engine.begin() as connection:
            result = connection.execute(query, {
                "strategy_id": strategy_id, "user_id": user_id, "title": title, "crypto1": crypto1,
                "crypto2": crypto2, "timeframe": timeframe, "principle": principle,
                "start_date": start_date, "split": split, "parameters": json.dumps(parameters),
                "position_sizing": position_sizing, "position_allocation": position_allocation,
            })
            row = result.fetchone()
        if row is None:
            raise ValueError(f"Strategy with id {strategy_id} was not found.")
        return self.get_strategy_by_id(strategy_id)

    def set_position_settings(self, strategy_id: int, position_sizing: str, position_allocation: float):
        # The sizing of the last backtest, used by paper and live sessions of this strategy.
        query = text("""
            UPDATE strategies SET position_sizing = :position_sizing, position_allocation = :position_allocation,
                   updated_at = NOW()
            WHERE id = :strategy_id
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "strategy_id": strategy_id, "position_sizing": position_sizing,
                "position_allocation": position_allocation,
            })

    def get_strategies(self, user_id: int | None = None):
        where = "WHERE s.user_id = :user_id" if user_id is not None else ""
        query = text(f"""
            SELECT s.id, s.user_id, s.principle, p.title AS principle_title, s.title, s.instrument_id AS crypto1,
                   s.instrument2_id AS crypto2, s.timeframe, s.start_date, s.split, s.parameters,
                   s.position_sizing, s.position_allocation, s.created_at, s.updated_at
            FROM strategies s LEFT JOIN principles p ON p.key = s.principle
            {where}
            ORDER BY s.title ASC, s.id ASC
        """)
        with engine.connect() as connection:
            result = connection.execute(query, {"user_id": user_id} if user_id is not None else {})
            return [StrategyEntity.from_dict(dict(row._mapping)) for row in result]

    def get_strategy_by_id(self, strategy_id: int):
        query = text("""
            SELECT s.id, s.user_id, s.principle, p.title AS principle_title, s.title, s.instrument_id AS crypto1,
                   s.instrument2_id AS crypto2, s.timeframe, s.start_date, s.split, s.parameters,
                   s.position_sizing, s.position_allocation, s.created_at, s.updated_at
            FROM strategies s LEFT JOIN principles p ON p.key = s.principle
            WHERE s.id = :strategy_id
        """)
        with engine.connect() as connection:
            result = connection.execute(query, {"strategy_id": strategy_id})
            row = result.fetchone()
        if row is None:
            raise ValueError(f"Strategy with id {strategy_id} was not found.")
        return StrategyEntity.from_dict(dict(row._mapping))