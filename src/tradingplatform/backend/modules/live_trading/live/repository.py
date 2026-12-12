import json
from datetime import datetime

from sqlalchemy import text

from database import engine
from modules.trading.repositories.session_repo import TradingSessionRepository

from modules.live_trading.live.status import UNFINISHED

# Columns update_order may change.
ORDER_COLUMNS = {
    "status", "status_reason", "exchange_order_id", "fill_price", "fee", "slippage", "filled_quantity",
    "deadline", "sent_at", "acknowledged_at", "finished_at", "lookup_attempts",
}

_UNFINISHED_SQL = "(" + ", ".join(f"'{s}'" for s in UNFINISHED) + ")"

# Status of the shadow session for each status of its live session (6.6.2).
# An emergency stop pauses the shadow: it keeps its position.
SHADOW_STATUS = {
    "running": "running",
    "paused": "paused",
    "emergency_stopped": "paused",
    "stopped": "stopped",
}


def _rows(result) -> list[dict]:
    return [dict(row._mapping) for row in result]


class LiveTradingRepository(TradingSessionRepository):
    # Live sessions live in the trading tables with mode = 'live' (8.4). The base
    # class limits every session query to SESSION_MODE, so this repository
    # only sees live sessions and the backend only paper sessions.
    SESSION_MODE = "live"
    ENGINE_NAME = "Live trading engine"

    def _run(self, query: str, params: dict, conn=None):
        if conn is not None:
            return conn.execute(text(query), params)
        with engine.begin() as connection:
            return _Buffered(connection.execute(text(query), params))

    # ---------------------------------------------------------------- orders
    def create_live_order(
        self, conn, *, session_id: int, instrument_id: int, candle_timestamp: datetime, side: str,
        quantity: float, signal: str, reference_price: float, expected_price: float | None,
        bid: float | None, ask: float | None, signal_id: int | None, client_order_id: str,
        leverage: int | None = None, reduce_only: bool = False,
    ) -> dict:
        # Stored with status 'pending' before anything is sent (6.4.3, ATN-11).
        # leverage is set for a spot margin order: opening or closing a short (6.2.2).
        row = conn.execute(text("""
            INSERT INTO trading_orders (
                session_id, instrument_id, candle_timestamp, side, order_type, quantity, signal,
                reference_price, fill_price, fee, slippage, status, bid, ask, price_source, signal_id,
                client_order_id, expected_price, leverage, reduce_only
            ) VALUES (
                :session_id, :instrument_id, :candle_timestamp, :side, 'market', :quantity, :signal,
                :reference_price, NULL, 0, 0, 'pending', :bid, :ask, 'exchange', :signal_id,
                CAST(:client_order_id AS UUID), :expected_price, :leverage, :reduce_only
            )
            RETURNING *
        """), {
            "session_id": session_id, "instrument_id": instrument_id, "candle_timestamp": candle_timestamp,
            "side": side, "quantity": quantity, "signal": signal, "reference_price": reference_price,
            "bid": bid, "ask": ask, "signal_id": signal_id, "client_order_id": client_order_id,
            "expected_price": expected_price, "leverage": leverage, "reduce_only": bool(reduce_only),
        }).fetchone()
        return dict(row._mapping)

    def get_unfinished_orders(self, session_id: int, conn=None) -> list[dict]:
        return _rows(self._run(f"""
            SELECT * FROM trading_orders
            WHERE session_id = :session_id AND status IN {_UNFINISHED_SQL}
            ORDER BY id
        """, {"session_id": session_id}, conn))

    def find_order(
        self, *, order_id: int | None = None, client_order_id: str | None = None,
        exchange_order_id: str | None = None, conn=None, for_update: bool = False,
    ) -> dict | None:
        # Only orders of live sessions; user_id comes along for ownership checks.
        if order_id is not None:
            condition, params = "o.id = :value", {"value": order_id}
        elif client_order_id:
            condition, params = "o.client_order_id::text = :value", {"value": str(client_order_id)}
        elif exchange_order_id:
            condition, params = "o.exchange_order_id = :value", {"value": exchange_order_id}
        else:
            return None

        query = f"""
            SELECT o.*, s.user_id, s.status AS session_status
            FROM trading_orders o
            JOIN trading_sessions s ON s.id = o.session_id
            WHERE {condition} AND s.mode = 'live'
        """
        if for_update:
            query += " FOR UPDATE OF o"
        row = self._run(query, params, conn).fetchone()
        return dict(row._mapping) if row else None

    def orders_to_send(self) -> list[dict]:
        return _rows(self._run("""
            SELECT o.*, s.user_id
            FROM trading_orders o
            JOIN trading_sessions s ON s.id = o.session_id
            WHERE s.mode = 'live' AND o.status = 'pending' AND o.sent_at IS NULL
            ORDER BY o.id
        """, {}))

    def mark_order_sent(self, order_id: int, sent_at: datetime, deadline: datetime) -> bool:
        # Committed before the HTTP request: after a crash the order is known
        # as sent, and is looked up instead of sent again (6.4.3).
        row = self._run("""
            UPDATE trading_orders
            SET sent_at = :sent_at, deadline = :deadline, updated_at = NOW()
            WHERE id = :order_id AND status = 'pending' AND sent_at IS NULL
            RETURNING id
        """, {"order_id": order_id, "sent_at": sent_at, "deadline": deadline}).fetchone()
        return row is not None

    def update_order(self, order_id: int, conn=None, **fields) -> None:
        unknown = set(fields) - ORDER_COLUMNS
        if unknown:
            raise ValueError(f"Unknown order columns: {sorted(unknown)}")
        if not fields:
            return
        assignments = ", ".join(f"{name} = :{name}" for name in fields)
        self._run(
            f"UPDATE trading_orders SET {assignments}, updated_at = NOW() WHERE id = :order_id",
            {"order_id": order_id, **fields},
            conn,
        )

    def orders_to_check(self, deadline_before: datetime, stale_before: datetime) -> list[dict]:
        # Sent orders whose outcome is not known after the deadline, and open
        # orders without news for a while (missed WebSocket messages).
        return _rows(self._run("""
            SELECT o.*, s.user_id
            FROM trading_orders o
            JOIN trading_sessions s ON s.id = o.session_id
            WHERE s.mode = 'live' AND (
                (o.status IN ('pending', 'unknown') AND o.sent_at IS NOT NULL AND o.deadline < :deadline_before)
                OR (o.status IN ('open', 'partially_filled') AND o.updated_at < :stale_before)
            )
            ORDER BY o.id
        """, {"deadline_before": deadline_before, "stale_before": stale_before}))

    # ----------------------------------------------------------------- fills
    def record_fill(
        self, conn, *, order_id: int, exec_id: str, quantity: float, price: float, fee: float,
        fee_asset: str | None, executed_at: datetime, source: str, raw: dict | None,
    ) -> bool:
        # False when this execution was already booked.
        row = conn.execute(text("""
            INSERT INTO exchange_fills (order_id, exec_id, quantity, price, fee, fee_asset, executed_at, source, raw)
            VALUES (:order_id, :exec_id, :quantity, :price, :fee, :fee_asset, :executed_at, :source,
                    CAST(:raw AS JSONB))
            ON CONFLICT (exec_id) DO NOTHING
            RETURNING id
        """), {
            "order_id": order_id, "exec_id": exec_id, "quantity": quantity, "price": price, "fee": fee,
            "fee_asset": fee_asset, "executed_at": executed_at, "source": source,
            "raw": json.dumps(raw, default=str) if raw is not None else None,
        }).fetchone()
        return row is not None

    def list_fills(self, session_id: int) -> list[dict]:
        return _rows(self._run("""
            SELECT f.* FROM exchange_fills f
            JOIN trading_orders o ON o.id = f.order_id
            WHERE o.session_id = :session_id
            ORDER BY f.executed_at, f.id
        """, {"session_id": session_id}))

    # -------------------------------------------------------------- sessions
    def set_live_status(self, session_id: int, status: str, *, reason: str | None = None, conn=None) -> dict | None:
        # For the live-only statuses ('stopping') and pauses with a reason.
        row = self._run("""
            UPDATE trading_sessions
            SET status = :status,
                pause_reason = CASE WHEN :status = 'paused' THEN :reason ELSE NULL END,
                paused_at = CASE WHEN :status = 'paused' THEN NOW() ELSE paused_at END,
                stopped_at = CASE WHEN :status = 'stopped' THEN NOW() ELSE stopped_at END,
                updated_at = NOW()
            WHERE id = :session_id AND mode = 'live'
            RETURNING *
        """, {"session_id": session_id, "status": status, "reason": reason}, conn).fetchone()
        if row is not None:
            self.sync_shadow(session_id, status, conn)
        return dict(row._mapping) if row else None

    def _update_session_status(self, session_id: int, status: str, conn) -> dict | None:
        # Pause from the API goes through the base class (pause_session).
        updated = super()._update_session_status(session_id, status, conn)
        if updated is not None:
            self.sync_shadow(session_id, status, conn)
        return updated

    # --------------------------------------------------------- shadow session
    def create_shadow_session(self, live_session_id: int, conn=None) -> dict:
        # AT-14 (6.6.2): a paper session with the same strategy, parameters,
        # settings snapshot and capital as the live session. The paper engine
        # runs it at the same candle close, so a difference comes only from
        # the execution.
        row = self._run("""
            INSERT INTO trading_sessions (
                user_id, strategy_id, status, timeframe, instrument_id, instrument2_id, principle,
                parameters, settings, initial_capital, cash, equity, started_at, mode, shadow_of_session_id
            )
            SELECT user_id, strategy_id, 'running', timeframe, instrument_id, instrument2_id, principle,
                   parameters, settings || jsonb_build_object('shadowOfSessionId', id),
                   initial_capital, initial_capital, initial_capital, started_at, 'paper', id
            FROM trading_sessions
            WHERE id = :live_session_id AND mode = 'live'
            RETURNING *
        """, {"live_session_id": live_session_id}, conn).fetchone()
        shadow = dict(row._mapping)
        self._run("""
            INSERT INTO trading_session_activity (session_id, event_type, description)
            VALUES (:session_id, 'started', :description)
        """, {"session_id": shadow["id"],
              "description": f"Shadow session of live session #{live_session_id} started."}, conn)
        return shadow

    def get_shadow_session(self, live_session_id: int, conn=None) -> dict | None:
        row = self._run("""
            SELECT * FROM trading_sessions WHERE shadow_of_session_id = :live_session_id AND mode = 'paper'
        """, {"live_session_id": live_session_id}, conn).fetchone()
        return dict(row._mapping) if row else None

    def sync_shadow(self, live_session_id: int, live_status: str, conn=None) -> None:
        # The shadow pauses, resumes and stops with its live session (6.6.2).
        # 'stopping' is left to the API, which closes the shadow's position
        # with the paper engine; 'stopped' is the fallback when that failed.
        target = SHADOW_STATUS.get(live_status)
        if target is None:
            return
        rows = _rows(self._run("""
            UPDATE trading_sessions
            SET status = :target,
                paused_at = CASE WHEN :target = 'paused' THEN NOW() ELSE paused_at END,
                stopped_at = CASE WHEN :target = 'stopped' THEN NOW() ELSE stopped_at END,
                updated_at = NOW()
            WHERE shadow_of_session_id = :live_session_id AND mode = 'paper'
              AND status <> 'stopped' AND status <> :target
            RETURNING id, status
        """, {"live_session_id": live_session_id, "target": target}, conn))
        event = {"running": "resumed", "paused": "paused", "stopped": "stopped"}[target]
        for row in rows:
            self._run("""
                INSERT INTO trading_session_activity (session_id, event_type, description)
                VALUES (:session_id, :event, :description)
            """, {"session_id": row["id"], "event": event,
                  "description": f"Shadow session follows live session #{live_session_id}: {target}."}, conn)

    def list_live_sessions(self, statuses: tuple[str, ...], user_id: int | None = None) -> list[dict]:
        query = "SELECT * FROM trading_sessions WHERE mode = 'live' AND status = ANY(:statuses)"
        params = {"statuses": list(statuses)}
        if user_id is not None:
            query += " AND user_id = :user_id"
            params["user_id"] = user_id
        return _rows(self._run(query + " ORDER BY id", params))

    def users_with_live_activity(self) -> list[int]:
        # Users whose executions must be followed: an active live session or an
        # order that is not finished yet.
        return [row[0] for row in self._run(f"""
            SELECT DISTINCT s.user_id
            FROM trading_sessions s
            WHERE s.mode = 'live' AND (
                s.status IN ('running', 'paused', 'stopping', 'emergency_stopped')
                OR EXISTS (
                    SELECT 1 FROM trading_orders o
                    WHERE o.session_id = s.id AND o.status IN {_UNFINISHED_SQL}
                )
            )
        """, {})]

    # ------------------------------------------------------------------ risk
    def set_risk_limits(self, session_id: int, limits: dict, conn=None) -> None:
        self._run(
            "UPDATE trading_sessions SET risk_limits = CAST(:limits AS JSONB), updated_at = NOW() "
            "WHERE id = :session_id AND mode = 'live'",
            {"session_id": session_id, "limits": json.dumps(limits)}, conn,
        )

    def set_risk_state(self, session_id: int, state: dict, conn=None) -> None:
        # The equity at the start of the UTC day, for the daily loss limit.
        self._run(
            "UPDATE trading_sessions SET risk_state = CAST(:state AS JSONB) WHERE id = :session_id AND mode = 'live'",
            {"session_id": session_id, "state": json.dumps(state)}, conn,
        )

    def count_sent_orders(self, session_id: int, since: datetime) -> int:
        return int(self._run("""
            SELECT COUNT(*) FROM trading_orders
            WHERE session_id = :session_id AND sent_at IS NOT NULL AND sent_at >= :since
        """, {"session_id": session_id, "since": since}).scalar() or 0)

    def user_exposure(self, user_id: int, exclude_session_id: int | None = None) -> float:
        # Value of the open positions of all live sessions of the user, at the
        # last price the engine marked them with, plus the part of their buy
        # orders that is not finished yet (working orders count at once,
        # FIA 1.2 and RTS 6 article 15(2); 6.5.10).
        return float(self._run("""
            SELECT
                COALESCE((
                    SELECT SUM(p.quantity * COALESCE(NULLIF(p.current_price, 0), p.average_entry_price))
                    FROM trading_positions p
                    JOIN trading_sessions s ON s.id = p.session_id
                    WHERE s.mode = 'live' AND s.user_id = :user_id AND s.status <> 'stopped'
                      AND p.quantity > 0 AND (CAST(:exclude AS BIGINT) IS NULL OR s.id <> :exclude)
                ), 0)
                + COALESCE((
                    SELECT SUM((o.quantity - COALESCE(o.filled_quantity, 0))
                               * COALESCE(NULLIF(o.ask, 0), o.reference_price))
                    FROM trading_orders o
                    JOIN trading_sessions s ON s.id = o.session_id
                    WHERE s.mode = 'live' AND s.user_id = :user_id AND o.side = 'buy'
                      AND o.status IN ('pending', 'unknown', 'open', 'partially_filled')
                      AND (CAST(:exclude AS BIGINT) IS NULL OR s.id <> :exclude)
                ), 0)
        """, {"user_id": user_id, "exclude": exclude_session_id}).scalar() or 0)

    def last_finished_orders(self, session_id: int, limit: int, conn=None) -> list[dict]:
        return _rows(self._run(f"""
            SELECT * FROM trading_orders
            WHERE session_id = :session_id AND status NOT IN {_UNFINISHED_SQL}
            ORDER BY COALESCE(finished_at, updated_at) DESC, id DESC
            LIMIT :limit
        """, {"session_id": session_id, "limit": limit}, conn))

    def paper_order_rates(self, user_id: int, strategy_id: int) -> tuple[int, int]:
        # The busiest hour and day of this strategy in Paper Trading (6.5.2).
        row = self._run("""
            WITH orders AS (
                SELECT o.session_id, o.candle_timestamp
                FROM trading_orders o
                JOIN trading_sessions s ON s.id = o.session_id
                WHERE s.mode = 'paper' AND s.user_id = :user_id AND s.strategy_id = :strategy_id
                  AND s.shadow_of_session_id IS NULL AND o.status = 'filled'
            )
            SELECT
                (SELECT COALESCE(MAX(n), 0) FROM (SELECT COUNT(*) AS n FROM orders
                    GROUP BY session_id, date_trunc('hour', candle_timestamp)) h),
                (SELECT COALESCE(MAX(n), 0) FROM (SELECT COUNT(*) AS n FROM orders
                    GROUP BY session_id, date_trunc('day', candle_timestamp)) d)
        """, {"user_id": user_id, "strategy_id": strategy_id}).fetchone()
        return (int(row[0]), int(row[1])) if row else (0, 0)

    # -------------------------------------------------------- emergency stop
    def get_emergency(self, user_id: int, conn=None) -> dict | None:
        row = self._run("""
            SELECT user_id, emergency_level AS level, emergency_at
            FROM user_risk_settings
            WHERE user_id = :user_id AND emergency_level IS NOT NULL
        """, {"user_id": user_id}, conn).fetchone()
        return dict(row._mapping) if row else None

    def set_emergency(self, user_id: int, level: int, conn) -> None:
        self._run("""
            INSERT INTO user_risk_settings (user_id, emergency_level, emergency_at, updated_at)
            VALUES (:user_id, :level, NOW(), NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                emergency_level = GREATEST(COALESCE(user_risk_settings.emergency_level, 0), EXCLUDED.emergency_level),
                emergency_at = COALESCE(user_risk_settings.emergency_at, EXCLUDED.emergency_at),
                updated_at = NOW()
        """, {"user_id": user_id, "level": level}, conn)

    def clear_emergency(self, user_id: int, conn) -> None:
        self._run("""
            UPDATE user_risk_settings SET emergency_level = NULL, emergency_at = NULL, updated_at = NOW()
            WHERE user_id = :user_id
        """, {"user_id": user_id}, conn)

    # --------------------------------------------------------- notifications
    def add_notification(
        self, user_id: int, kind: str, title: str, message: str, *, session_id: int | None = None,
        action_required: bool = False, dedup_key: str | None = None, conn=None,
    ) -> bool:
        # Shown in the app. action_required marks the events that ask for
        # action (6.5.6); those would also be emailed once email exists.
        # A dedup_key makes the same event (one worker outage) notify once.
        row = self._run("""
            INSERT INTO notifications (user_id, session_id, kind, title, message, action_required, dedup_key)
            VALUES (:user_id, :session_id, :kind, :title, :message, :action_required, :dedup_key)
            ON CONFLICT (user_id, dedup_key) DO NOTHING
            RETURNING id
        """, {
            "user_id": user_id, "session_id": session_id, "kind": kind, "title": title[:200],
            "message": message, "action_required": action_required, "dedup_key": dedup_key,
        }, conn).fetchone()
        return row is not None

    def list_notifications(self, user_id: int, unread_only: bool = False, limit: int = 100) -> list[dict]:
        query = "SELECT * FROM notifications WHERE user_id = :user_id"
        if unread_only:
            query += " AND read_at IS NULL"
        return _rows(self._run(query + " ORDER BY created_at DESC, id DESC LIMIT :limit",
                               {"user_id": user_id, "limit": limit}))

    def mark_notifications_read(self, user_id: int, notification_id: int | None = None) -> int:
        query = "UPDATE notifications SET read_at = NOW() WHERE user_id = :user_id AND read_at IS NULL"
        params = {"user_id": user_id}
        if notification_id is not None:
            query += " AND id = :id"
            params["id"] = notification_id
        return len(_rows(self._run(query + " RETURNING id", params)))

    # -------------------------------------------------------------- heartbeat
    def beat(self, name: str, started_at: datetime, live_trading_enabled: bool, version: str | None = None) -> None:
        self._run("""
            INSERT INTO worker_heartbeat (name, last_seen, started_at, live_trading_enabled, version)
            VALUES (:name, NOW(), :started_at, :enabled, :version)
            ON CONFLICT (name) DO UPDATE SET
                last_seen = NOW(), started_at = EXCLUDED.started_at,
                live_trading_enabled = EXCLUDED.live_trading_enabled, version = EXCLUDED.version
        """, {"name": name, "started_at": started_at, "enabled": live_trading_enabled, "version": version})

    def get_heartbeat(self, name: str) -> dict | None:
        row = self._run("SELECT *, NOW() AS db_now FROM worker_heartbeat WHERE name = :name", {"name": name}).fetchone()
        return dict(row._mapping) if row else None

    def users_with_active_live_sessions(self) -> list[int]:
        return [row[0] for row in self._run("""
            SELECT DISTINCT user_id FROM trading_sessions
            WHERE mode = 'live' AND status IN ('running', 'paused', 'stopping', 'emergency_stopped')
        """, {})]

    # --------------------------------------------------------- reconciliation
    def start_reconciliation(self, user_id: int, trigger: str) -> int:
        return int(self._run("""
            INSERT INTO reconciliation_runs (user_id, trigger, status) VALUES (:user_id, :trigger, 'running')
            RETURNING id
        """, {"user_id": user_id, "trigger": trigger}).scalar())

    def finish_reconciliation(self, run_id: int, status: str, differences: list[dict], external_orders: int,
                              error: str | None) -> None:
        self._run("""
            UPDATE reconciliation_runs
            SET status = :status, differences = CAST(:differences AS JSONB), external_orders = :external,
                error = :error, finished_at = NOW()
            WHERE id = :id
        """, {"id": run_id, "status": status, "differences": json.dumps(differences, default=str),
              "external": external_orders, "error": error})

    def last_reconciliation_start(self, user_id: int) -> datetime | None:
        # Start of the last run that read Kraken's closed orders completely.
        return self._run("""
            SELECT MAX(started_at) FROM reconciliation_runs
            WHERE user_id = :user_id AND status IN ('ok', 'differences')
        """, {"user_id": user_id}).scalar()

    def list_reconciliations(self, user_id: int, limit: int = 20) -> list[dict]:
        return _rows(self._run("""
            SELECT * FROM reconciliation_runs WHERE user_id = :user_id ORDER BY id DESC LIMIT :limit
        """, {"user_id": user_id, "limit": limit}))

    def first_live_session_start(self, user_id: int) -> datetime | None:
        return self._run(
            "SELECT MIN(created_at) FROM trading_sessions WHERE mode = 'live' AND user_id = :user_id",
            {"user_id": user_id},
        ).scalar()

    def sent_unfinished_orders(self, user_id: int) -> list[dict]:
        return _rows(self._run(f"""
            SELECT o.*, s.user_id
            FROM trading_orders o
            JOIN trading_sessions s ON s.id = o.session_id
            WHERE s.mode = 'live' AND s.user_id = :user_id AND o.sent_at IS NOT NULL
              AND o.status IN {_UNFINISHED_SQL}
            ORDER BY o.id
        """, {"user_id": user_id}))

    def users_with_finished_orders(self, since: datetime) -> list[int]:
        return [row[0] for row in self._run("""
            SELECT DISTINCT s.user_id
            FROM trading_orders o
            JOIN trading_sessions s ON s.id = o.session_id
            WHERE s.mode = 'live' AND o.finished_at >= :since AND o.sent_at IS NOT NULL
        """, {"since": since})]

    def set_position_quantity(self, session_id: int, instrument_id: int, quantity: float, conn=None) -> None:
        # Kraken holds less than the session's position: the position follows
        # Kraken (ATN-04). Entry price and fees stay, so the loss shows in the equity.
        self._run("""
            UPDATE trading_positions
            SET quantity = CAST(:quantity AS NUMERIC),
                side = CASE WHEN CAST(:quantity AS NUMERIC) > 0 THEN side ELSE 'flat' END,
                updated_at = NOW()
            WHERE session_id = :session_id AND instrument_id = :instrument_id
        """, {"session_id": session_id, "instrument_id": instrument_id, "quantity": quantity}, conn)

    def instrument_symbol(self, instrument_id: int) -> str | None:
        # The Kraken pair ("BTC/USD"): instruments.symbol only holds the base asset.
        row = self._run(
            "SELECT base_asset, quote_asset FROM instruments WHERE id = :id", {"id": instrument_id},
        ).fetchone()
        return f"{row.base_asset}/{row.quote_asset}" if row else None

    def latest_paper_session_id(self, user_id: int, strategy_id: int) -> int | None:
        # The paper session Ga live compares with when none is given (6.5.1).
        value = self._run("""
            SELECT id FROM trading_sessions
            WHERE mode = 'paper' AND user_id = :user_id AND strategy_id = :strategy_id
              AND shadow_of_session_id IS NULL
            ORDER BY created_at DESC, id DESC
            LIMIT 1
        """, {"user_id": user_id, "strategy_id": strategy_id}).scalar()
        return int(value) if value is not None else None

    def latest_backtest_drawdown(self, strategy_id: int) -> float | None:
        # Maximum drawdown of the most recent backtest, for the checklist (6.5.1).
        value = self._run("""
            SELECT max_drawdown FROM backtests
            WHERE strategy_id = :strategy_id AND max_drawdown IS NOT NULL
            ORDER BY created_at DESC, id DESC
            LIMIT 1
        """, {"strategy_id": strategy_id}).scalar()
        return float(value) if value is not None else None

    def count_paper_round_trips(self, user_id: int, strategy_id: int) -> int:
        # Completed trades in Paper Trading with the same strategy (RISK-15).
        return int(self._run("""
            SELECT COUNT(*)
            FROM trading_trades t
            JOIN trading_sessions s ON s.id = t.session_id
            WHERE s.mode = 'paper' AND s.user_id = :user_id AND s.strategy_id = :strategy_id
              AND s.shadow_of_session_id IS NULL
        """, {"user_id": user_id, "strategy_id": strategy_id}).scalar() or 0)


class _Buffered:
    # Keeps the rows of a result after its connection is closed.
    def __init__(self, result):
        self._rows = result.fetchall() if result.returns_rows else []

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def scalar(self):
        return self._rows[0][0] if self._rows else None

    def __iter__(self):
        return iter(self._rows)
