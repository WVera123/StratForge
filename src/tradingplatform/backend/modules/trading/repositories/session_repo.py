
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import text

from database import engine


class TradingSessionRepository:
    # Paper and live sessions share these tables (research document 8.4).
    # Every session query is limited to this mode, so the paper engine and
    # the API never see a live session. The Automated Trading PoC uses a
    # subclass with SESSION_MODE = "live".
    SESSION_MODE = "paper"
    ENGINE_NAME = "Paper trading engine"

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value or {}, default=str, allow_nan=False)

    @staticmethod
    def _mapping(row):
        return dict(row._mapping) if row is not None else None

    @contextmanager
    def transaction(self):
        with engine.begin() as conn:
            yield conn

    def get_instrument_id(self, symbol: str) -> int | None:
        query = text(
            "SELECT id FROM instruments WHERE symbol = :symbol LIMIT 1"
        )
        with engine.connect() as conn:
            row = conn.execute(query, {"symbol": symbol}).fetchone()

        return int(row.id) if row else None

    def create_session(
        self,
        *,
        user_id: int,
        strategy: dict,
        settings: dict,
        parameters: dict | None = None,
        parent_session_id: int | None = None,
    ) -> dict:
        # parameters overrides the strategy's current parameters (used by Run again,
        # which repeats the stopped session exactly as it ran).
        query = text("""
            INSERT INTO trading_sessions (
                user_id,
                strategy_id,
                status,
                timeframe,
                instrument_id,
                instrument2_id,
                principle,
                parameters,
                settings,
                initial_capital,
                cash,
                equity,
                started_at,
                parent_session_id,
                mode
            ) VALUES (
                :user_id,
                :strategy_id,
                'running',
                :timeframe,
                :instrument_id,
                :instrument2_id,
                :principle,
                CAST(:parameters AS jsonb),
                CAST(:settings AS jsonb),
                :initial_capital,
                :initial_capital,
                :initial_capital,
                NOW(),
                :parent_session_id,
                :mode
            )
            RETURNING *
        """)

        params = {
            "user_id": user_id,
            "strategy_id": strategy["id"],
            "timeframe": strategy["timeframe"],
            "instrument_id": strategy["crypto1"],
            "instrument2_id": strategy.get("crypto2"),
            "principle": strategy["principle"],
            "parameters": self._json(
                parameters if parameters is not None else strategy.get("parameters")
            ),
            "parent_session_id": parent_session_id,
            "mode": self.SESSION_MODE,
            "settings": self._json(settings),
            "initial_capital": float(
                settings.get(
                    "initialCapital",
                    settings.get("initial_capital", 10000),
                )
            ),
        }

        with engine.begin() as conn:
            row = conn.execute(query, params).fetchone()
            session = self._mapping(row)

            conn.execute(
                text("""
                    INSERT INTO trading_session_activity (
                        session_id,
                        event_type,
                        description
                    )
                    VALUES (
                        :session_id,
                        'started',
                        :description
                    )
                """),
                {
                    "session_id": session["id"],
                    "description": (
                        f"{self.ENGINE_NAME} started (run again of session #{parent_session_id})."
                        if parent_session_id
                        else f"{self.ENGINE_NAME} started."
                    ),
                },
            )

        return session

    def get_session(
        self,
        session_id: int,
        user_id: int | None = None,
        conn=None,
        for_update: bool = False,
    ) -> dict | None:
        sql = """
            SELECT *
            FROM trading_sessions
            WHERE id = :session_id AND mode = :mode
        """
        params = {"session_id": session_id, "mode": self.SESSION_MODE}

        if user_id is not None:
            sql += " AND user_id = :user_id"
            params["user_id"] = user_id

        if for_update:
            # Row lock: serialises the market-data worker and API actions
            # (stop/pause) that change the same session.
            if conn is None:
                raise ValueError("A row lock requires an open transaction.")
            sql += " FOR UPDATE"

        if conn is not None:
            row = conn.execute(text(sql), params).fetchone()
        else:
            with engine.connect() as connection:
                row = connection.execute(text(sql), params).fetchone()

        return self._mapping(row)

    def list_sessions(
        self,
        user_id: int,
        status: str | None = None,
        include_shadows: bool = False,
    ) -> list[dict]:
        # A shadow session belongs to its live session (AT-14). It is listed
        # in Paper Trading as read-only, but never counted in the portfolio.
        sql = "SELECT * FROM trading_sessions WHERE user_id = :user_id AND mode = :mode"
        if not include_shadows:
            sql += " AND shadow_of_session_id IS NULL"
        params = {"user_id": user_id, "mode": self.SESSION_MODE}

        if status:
            sql += " AND status = :status"
            params["status"] = status

        sql += " ORDER BY created_at DESC, id DESC"

        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(text(sql), params)
            ]

    def list_running_sessions(self) -> list[dict]:
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(text("""
                    SELECT *
                    FROM trading_sessions
                    WHERE status = 'running' AND mode = :mode
                    ORDER BY id
                """), {"mode": self.SESSION_MODE})
            ]

    def list_markable_sessions(self) -> list[dict]:
        # Running sessions trade; paused sessions only get their open positions revalued.
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(text("""
                    SELECT *
                    FROM trading_sessions
                    WHERE status IN ('running', 'paused') AND mode = :mode
                    ORDER BY id
                """), {"mode": self.SESSION_MODE})
            ]

    def get_session_activity(
        self,
        session_id: int,
        limit: int = 10,
    ) -> list[dict]:
        query = text("""
            SELECT
                id,
                session_id,
                event_type,
                description,
                created_at
            FROM trading_session_activity
            WHERE session_id = :session_id
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)

        with engine.connect() as conn:
            rows = conn.execute(
                query,
                {
                    "session_id": session_id,
                    "limit": limit,
                },
            ).fetchall()

        return [dict(row._mapping) for row in rows]

    def add_activity(self, session_id: int, event_type: str, description: str, conn=None) -> None:
        query = text("""
            INSERT INTO trading_session_activity (session_id, event_type, description)
            VALUES (:session_id, :event_type, :description)
        """)
        params = {"session_id": session_id, "event_type": event_type, "description": description}

        if conn is not None:
            conn.execute(query, params)
        else:
            with engine.begin() as connection:
                connection.execute(query, params)

    def get_skipped_orders(self, session_id: int, limit: int = 20) -> list[dict]:
        # Orders that were not placed because they were below the exchange
        # minimum; the frontend shows a warning for these.
        query = text("""
            SELECT id, session_id, event_type, description, created_at
            FROM trading_session_activity
            WHERE session_id = :session_id AND event_type = 'order_skipped'
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)

        with engine.connect() as conn:
            rows = conn.execute(query, {"session_id": session_id, "limit": limit}).fetchall()

        return [dict(row._mapping) for row in rows]

    def update_session_status(
        self,
        session_id: int,
        status: str,
        conn=None,
    ) -> dict | None:
        if conn is not None:
            return self._update_session_status(session_id, status, conn)

        with engine.begin() as connection:
            return self._update_session_status(session_id, status, connection)

    def _update_session_status(
        self,
        session_id: int,
        status: str,
        conn,
    ) -> dict | None:
        if status not in {"running", "paused", "stopped"}:
            raise ValueError("Invalid session status.")

        event_mapping = {
            ("running", "paused"): (
                "paused",
                f"{self.ENGINE_NAME} paused.",
            ),
            ("paused", "running"): (
                "resumed",
                f"{self.ENGINE_NAME} resumed.",
            ),
            ("running", "stopped"): (
                "stopped",
                f"{self.ENGINE_NAME} stopped.",
            ),
            ("paused", "stopped"): (
                "stopped",
                f"{self.ENGINE_NAME} stopped.",
            ),
        }

        # Lock the session row to prevent concurrent status changes from creating inconsistent activity events.
        current = conn.execute(
            text("""
                SELECT status
                FROM trading_sessions
                WHERE id = :session_id AND mode = :mode
                FOR UPDATE
            """),
            {"session_id": session_id, "mode": self.SESSION_MODE},
        ).fetchone()

        if current is None:
            return None

        previous_status = current.status

        if previous_status == status:
            return self.get_session(session_id, conn=conn)

        query = text("""
            UPDATE trading_sessions
            SET status = :status,
                started_at = CASE
                    WHEN :status = 'running' AND started_at IS NULL
                    THEN NOW()
                    ELSE started_at
                END,
                paused_at = CASE
                    WHEN :status = 'paused' THEN NOW()
                    ELSE paused_at
                END,
                stopped_at = CASE
                    WHEN :status = 'stopped' THEN NOW()
                    ELSE stopped_at
                END,
                updated_at = NOW()
            WHERE id = :session_id
            RETURNING *
        """)

        row = conn.execute(
            query,
            {
                "session_id": session_id,
                "status": status,
            },
        ).fetchone()

        session = self._mapping(row)

        event = event_mapping.get((previous_status, status))

        if event:
            event_type, description = event

            conn.execute(
                text("""
                    INSERT INTO trading_session_activity (
                        session_id,
                        event_type,
                        description
                    )
                    VALUES (
                        :session_id,
                        :event_type,
                        :description
                    )
                """),
                {
                    "session_id": session_id,
                    "event_type": event_type,
                    "description": description,
                },
            )

        return session

    def update_session_portfolio(
        self,
        session_id: int,
        *,
        cash: float,
        realized_pnl: float,
        unrealized_pnl: float,
        equity: float,
        timestamp: datetime | None = None,
        conn=None,
    ):
        query = text("""
            UPDATE trading_sessions
            SET cash = :cash,
                realized_pnl = :realized_pnl,
                unrealized_pnl = :unrealized_pnl,
                equity = :equity,
                last_processed_at = COALESCE(:timestamp, last_processed_at),
                updated_at = NOW()
            WHERE id = :session_id
        """)

        params = {
            "session_id": session_id,
            "cash": cash,
            "realized_pnl": realized_pnl,
            "unrealized_pnl": unrealized_pnl,
            "equity": equity,
            "timestamp": timestamp,
        }

        if conn is not None:
            conn.execute(query, params)
        else:
            with engine.begin() as connection:
                connection.execute(query, params)

    def claim_candle(
        self,
        session_id: int,
        timeframe: str,
        candle_timestamp: datetime,
        conn=None,
    ) -> int | None:
        # Returns the id of the new claim (used as the signal id on orders),
        # or None when this candle was already processed for the session.
        query = text("""
            INSERT INTO trading_candle_executions (
                session_id, timeframe, candle_timestamp
            )
            VALUES (
                :session_id, :timeframe, :candle_timestamp
            )
            ON CONFLICT (session_id, timeframe, candle_timestamp)
            DO NOTHING
            RETURNING id
        """)

        params = {
            "session_id": session_id,
            "timeframe": timeframe,
            "candle_timestamp": candle_timestamp,
        }

        # When a connection is passed, the claim commits or rolls back
        # together with the orders it guards.
        if conn is not None:
            row = conn.execute(query, params).fetchone()
        else:
            with engine.begin() as connection:
                row = connection.execute(query, params).fetchone()

        return int(row.id) if row is not None else None

    def upsert_position(
        self,
        *,
        session_id: int,
        instrument_id: int,
        quantity: float,
        average_entry_price: float,
        current_price: float,
        realized_pnl: float,
        unrealized_pnl: float,
        side: str,
        entry_timestamp: datetime | None = None,
        entry_fees: float = 0.0,
        conn=None,
    ):
        query = text("""
            INSERT INTO trading_positions (
                session_id, instrument_id, quantity, side, average_entry_price,
                current_price, realized_pnl, unrealized_pnl, entry_timestamp, entry_fees
            ) VALUES (
                :session_id, :instrument_id, :quantity, :side, :average_entry_price,
                :current_price, :realized_pnl, :unrealized_pnl, :entry_timestamp, :entry_fees
            )
            ON CONFLICT (session_id, instrument_id) DO UPDATE SET
                quantity = EXCLUDED.quantity,
                side = EXCLUDED.side,
                average_entry_price = EXCLUDED.average_entry_price,
                current_price = EXCLUDED.current_price,
                realized_pnl = EXCLUDED.realized_pnl,
                unrealized_pnl = EXCLUDED.unrealized_pnl,
                entry_timestamp = EXCLUDED.entry_timestamp,
                entry_fees = EXCLUDED.entry_fees,
                updated_at = NOW()
        """)

        params = {
            "session_id": session_id,
            "instrument_id": instrument_id,
            "quantity": quantity,
            "side": side,
            "average_entry_price": average_entry_price,
            "current_price": current_price,
            "realized_pnl": realized_pnl,
            "unrealized_pnl": unrealized_pnl,
            "entry_timestamp": entry_timestamp,
            "entry_fees": entry_fees,
        }

        if conn is not None:
            conn.execute(query, params)
        else:
            with engine.begin() as connection:
                connection.execute(query, params)

    def get_positions(
        self,
        session_id: int,
        conn=None,
    ) -> list[dict]:
        query = text("""
            SELECT *
            FROM trading_positions
            WHERE session_id = :session_id
            ORDER BY instrument_id
        """)
        params = {"session_id": session_id}

        if conn is not None:
            rows = conn.execute(query, params).all()
        else:
            with engine.connect() as connection:
                rows = connection.execute(query, params).all()

        return [dict(row._mapping) for row in rows]

    def create_order(
        self,
        *,
        session_id: int,
        instrument_id: int,
        candle_timestamp: datetime,
        side: str,
        quantity: float,
        signal: str,
        reference_price: float,
        fill_price: float,
        fee: float,
        slippage: float,
        status: str = "filled",
        bid: float | None = None,
        ask: float | None = None,
        price_source: str = "candle",
        signal_id: int | None = None,
        conn=None,
    ) -> dict:
        # bid/ask: best quote at execution time; price_source tells whether
        # the fill used the ask (buy), the bid (sell) or the candle price.
        query = text("""
            INSERT INTO trading_orders (
                session_id, instrument_id, candle_timestamp, side, order_type, quantity,
                signal, reference_price, fill_price, fee, slippage, status,
                bid, ask, price_source, signal_id
            ) VALUES (
                :session_id, :instrument_id, :candle_timestamp, :side, 'market', :quantity,
                :signal, :reference_price, :fill_price, :fee, :slippage, :status,
                :bid, :ask, :price_source, :signal_id
            )
            RETURNING *
        """)

        params = {
            "session_id": session_id,
            "instrument_id": instrument_id,
            "candle_timestamp": candle_timestamp,
            "side": side,
            "quantity": quantity,
            "signal": signal,
            "reference_price": reference_price,
            "fill_price": fill_price,
            "fee": fee,
            "slippage": slippage,
            "status": status,
            "bid": bid,
            "ask": ask,
            "price_source": price_source,
            "signal_id": signal_id,
        }

        if conn is not None:
            row = conn.execute(query, params).fetchone()
        else:
            with engine.begin() as connection:
                row = connection.execute(query, params).fetchone()

        return self._mapping(row)

    def create_trade(
        self,
        *,
        session_id: int,
        instrument_id: int,
        side: str,
        quantity: float,
        entry_price: float,
        exit_price: float,
        entry_timestamp: datetime,
        exit_timestamp: datetime,
        gross_pnl: float,
        fees: float,
        net_pnl: float,
        exit_reason: str | None = None,
        conn=None,
    ) -> dict:
        query = text("""
            INSERT INTO trading_trades (
                session_id, instrument_id, side, quantity, entry_price, exit_price,
                entry_timestamp, exit_timestamp, gross_pnl, fees, net_pnl, exit_reason
            ) VALUES (
                :session_id, :instrument_id, :side, :quantity, :entry_price, :exit_price,
                :entry_timestamp, :exit_timestamp, :gross_pnl, :fees, :net_pnl, :exit_reason
            )
            RETURNING *
        """)

        params = {
            "session_id": session_id,
            "instrument_id": instrument_id,
            "side": side,
            "quantity": quantity,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "entry_timestamp": entry_timestamp,
            "exit_timestamp": exit_timestamp,
            "gross_pnl": gross_pnl,
            "fees": fees,
            "net_pnl": net_pnl,
            "exit_reason": exit_reason,
        }

        if conn is not None:
            row = conn.execute(query, params).fetchone()
        else:
            with engine.begin() as connection:
                row = connection.execute(query, params).fetchone()

        return self._mapping(row)

    def list_orders(
        self,
        session_id: int,
        limit: int = 200,
    ) -> list[dict]:
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(text("""
                    SELECT *
                    FROM trading_orders
                    WHERE session_id = :session_id
                    ORDER BY created_at DESC, id DESC
                    LIMIT :limit
                """), {"session_id": session_id, "limit": limit})
            ]

    def list_trades(
        self,
        session_id: int,
        limit: int = 200,
    ) -> list[dict]:
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(text("""
                    SELECT *
                    FROM trading_trades
                    WHERE session_id = :session_id
                    ORDER BY exit_timestamp DESC, id DESC
                    LIMIT :limit
                """), {"session_id": session_id, "limit": limit})
            ]

    def get_latest_market_candle(
        self,
        instrument_id: int,
        timeframe: str,
        at_or_before: datetime | None = None,
    ):
        sql = """
            SELECT timestamp, open, high, low, close, volume
            FROM candles
            WHERE instrument_id = :instrument_id
              AND timeframe = :timeframe
        """
        params = {
            "instrument_id": instrument_id,
            "timeframe": timeframe,
        }

        if at_or_before is not None:
            sql += " AND timestamp <= :at_or_before"
            params["at_or_before"] = at_or_before

        sql += " ORDER BY timestamp DESC LIMIT 1"

        with engine.connect() as conn:
            row = conn.execute(text(sql), params).fetchone()

        return self._mapping(row)

    def get_market_candle(
        self,
        instrument_id: int,
        timeframe: str,
        timestamp: datetime,
    ):
        query = text("""
            SELECT timestamp, open, high, low, close, volume
            FROM candles
            WHERE instrument_id = :instrument_id
              AND timeframe = :timeframe
              AND timestamp = :timestamp
            LIMIT 1
        """)

        with engine.connect() as conn:
            row = conn.execute(
                query,
                {
                    "instrument_id": instrument_id,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                },
            ).fetchone()

        return self._mapping(row)
  
    def get_all_session_orders(self, session_id: int) -> list[dict]:
        # Every order with an executed part, in execution order, for the equity
        # replay: also a live order canceled or expired after a partial fill.
        query = text("""
            SELECT *
            FROM trading_orders
            WHERE session_id = :session_id
              AND (status = 'filled' OR COALESCE(filled_quantity, 0) > 0)
            ORDER BY candle_timestamp ASC, id ASC
        """)
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(query, {"session_id": session_id})
            ]

    def get_all_session_trades(self, session_id: int) -> list[dict]:
        #Return every completed trade in chronological order for metrics.
        query = text("""
            SELECT *
            FROM trading_trades
            WHERE session_id = :session_id
            ORDER BY exit_timestamp ASC, id ASC
        """)
        with engine.connect() as conn:
            return [
                dict(row._mapping)
                for row in conn.execute(query, {"session_id": session_id})
            ]