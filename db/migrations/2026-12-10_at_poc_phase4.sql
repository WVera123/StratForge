-- Run once on the existing database, after 2026-12-10_at_poc_phase3.sql.
-- Automated Trading Proof of Concept, phase 4a and 4b (research document 6.4
-- and 8.4): the session tables get a neutral name, live sessions share them
-- with paper sessions, and orders get the full order lifecycle and the fills
-- reported by Kraken.
--
-- Run it as the owner of the tables. Existing sessions and orders are paper
-- sessions and filled or rejected orders; nothing about them changes. Grants
-- move with a renamed table or sequence.

BEGIN;

-- Paper and live sessions share these tables, so "paper_" becomes "trading_".
ALTER TABLE IF EXISTS paper_sessions RENAME TO trading_sessions;
ALTER TABLE IF EXISTS paper_session_activity RENAME TO trading_session_activity;
ALTER TABLE IF EXISTS paper_candle_executions RENAME TO trading_candle_executions;
ALTER TABLE IF EXISTS paper_orders RENAME TO trading_orders;
ALTER TABLE IF EXISTS paper_positions RENAME TO trading_positions;
ALTER TABLE IF EXISTS paper_trades RENAME TO trading_trades;

-- Constraints, indexes and id sequences keep their old name after a table
-- rename. They are renamed too, so an existing database matches creates.sql.
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN
        SELECT c.conrelid::regclass AS table_name, c.conname
        FROM pg_constraint c
        JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE n.nspname = current_schema() AND c.conname LIKE 'paper\_%'
    LOOP
        EXECUTE format('ALTER TABLE %s RENAME CONSTRAINT %I TO %I',
            r.table_name, r.conname, 'trading_' || substr(r.conname, 7));
    END LOOP;

    FOR r IN
        SELECT c.relname, c.relkind
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema()
          AND c.relkind IN ('i', 'S')
          AND (c.relname LIKE 'paper\_%' OR c.relname LIKE 'ix\_paper\_%' OR c.relname LIKE 'ux\_paper\_%')
    LOOP
        EXECUTE format('ALTER %s %I RENAME TO %I',
            CASE r.relkind WHEN 'S' THEN 'SEQUENCE' ELSE 'INDEX' END,
            r.relname, replace(r.relname, 'paper_', 'trading_'));
    END LOOP;
END $$;

-- The backend only reads mode = 'paper', the PoC only mode = 'live'.
ALTER TABLE trading_sessions
    ADD COLUMN IF NOT EXISTS mode VARCHAR(8) NOT NULL DEFAULT 'paper',
    ADD COLUMN IF NOT EXISTS pause_reason TEXT;

ALTER TABLE trading_sessions DROP CONSTRAINT IF EXISTS trading_sessions_mode_check;
ALTER TABLE trading_sessions ADD CONSTRAINT trading_sessions_mode_check CHECK (mode IN ('paper', 'live'));

-- 'stopping': a live session waits for the sell order of its position.
ALTER TABLE trading_sessions DROP CONSTRAINT IF EXISTS trading_sessions_status_check;
ALTER TABLE trading_sessions ADD CONSTRAINT trading_sessions_status_check
    CHECK (status IN ('running', 'paused', 'stopping', 'stopped'));

CREATE INDEX IF NOT EXISTS ix_trading_sessions_mode_status ON trading_sessions (mode, status);

-- Order lifecycle (6.4.2). A live order is stored before it is sent, so the
-- fill price is only known later.
ALTER TABLE trading_orders
    ALTER COLUMN fill_price DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS client_order_id UUID,
    ADD COLUMN IF NOT EXISTS exchange_order_id VARCHAR(64),
    ADD COLUMN IF NOT EXISTS expected_price NUMERIC(30,10),
    ADD COLUMN IF NOT EXISTS filled_quantity NUMERIC(30,10) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS deadline TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS sent_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS acknowledged_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS status_reason TEXT,
    ADD COLUMN IF NOT EXISTS lookup_attempts INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE trading_orders DROP CONSTRAINT IF EXISTS trading_orders_status_check;
ALTER TABLE trading_orders ADD CONSTRAINT trading_orders_status_check CHECK (status IN (
    'filled', 'rejected', 'pending', 'unknown', 'open', 'partially_filled', 'canceled', 'expired', 'not_placed'
));

CREATE UNIQUE INDEX IF NOT EXISTS ux_trading_orders_client_order_id ON trading_orders (client_order_id)
    WHERE client_order_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_trading_orders_exchange_order_id ON trading_orders (exchange_order_id)
    WHERE exchange_order_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_trading_orders_unfinished ON trading_orders (status)
    WHERE status IN ('pending', 'unknown', 'open', 'partially_filled');

ALTER TABLE trading_session_activity DROP CONSTRAINT IF EXISTS trading_session_activity_event_type_check;
ALTER TABLE trading_session_activity ADD CONSTRAINT trading_session_activity_event_type_check CHECK (event_type IN (
    'started', 'paused', 'resumed', 'stopped', 'order_skipped',
    'stopping', 'order_sent', 'order_open', 'order_filled', 'order_rejected', 'order_unknown',
    'order_not_placed', 'order_canceled', 'candle_skipped', 'auto_paused'
));

-- Every (partial) execution reported by Kraken. exec_id is unique, so an
-- execution that arrives twice (WebSocket snapshot, REST lookup) is booked once.
CREATE TABLE IF NOT EXISTS exchange_fills (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES trading_orders(id) ON DELETE CASCADE,
    exec_id VARCHAR(64) NOT NULL UNIQUE,
    quantity NUMERIC(30,10) NOT NULL,
    price NUMERIC(30,10) NOT NULL,
    fee NUMERIC(30,10) NOT NULL DEFAULT 0,
    fee_asset VARCHAR(16),
    executed_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source VARCHAR(16) NOT NULL CHECK (source IN ('websocket', 'rest')),
    raw JSONB
);
CREATE INDEX IF NOT EXISTS ix_exchange_fills_order ON exchange_fills (order_id, executed_at);

GRANT SELECT, INSERT ON exchange_fills TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE exchange_fills_id_seq TO stratforge_app;

COMMIT;
