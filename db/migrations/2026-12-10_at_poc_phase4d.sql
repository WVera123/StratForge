-- Run once on the existing database, after 2026-12-10_at_poc_phase4c.sql.
-- Automated Trading Proof of Concept, phase 4d (research document 6.4.4,
-- 6.5.5, 6.5.6 and 8.4): reconciliation with Kraken, the worker heartbeat
-- and notifications.
--
-- Run it as the owner of the tables. Paper sessions do not change.

BEGIN;

-- Result of every comparison with Kraken (6.4.4, 6.5.7).
CREATE TABLE IF NOT EXISTS reconciliation_runs (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    trigger VARCHAR(16) NOT NULL CHECK (trigger IN ('startup', 'reconnect', 'order', 'periodic', 'resume', 'manual')),
    status VARCHAR(16) NOT NULL CHECK (status IN ('running', 'ok', 'differences', 'failed')),
    differences JSONB NOT NULL DEFAULT '[]'::jsonb,
    external_orders INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_reconciliation_runs_user ON reconciliation_runs (user_id, started_at DESC);

-- Last sign of life of the worker (6.5.5). The API reports an outage.
CREATE TABLE IF NOT EXISTS worker_heartbeat (
    name VARCHAR(64) PRIMARY KEY,
    last_seen TIMESTAMPTZ NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    live_trading_enabled BOOLEAN NOT NULL DEFAULT FALSE
);

-- Notifications in the app (6.5.6). action_required marks the events that
-- ask for action; those would also be emailed once StratForge sends email.
-- dedup_key: one notification per event, e.g. per worker outage.
CREATE TABLE IF NOT EXISTS notifications (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id BIGINT REFERENCES trading_sessions(id) ON DELETE CASCADE,
    kind VARCHAR(32) NOT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    action_required BOOLEAN NOT NULL DEFAULT FALSE,
    dedup_key VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    read_at TIMESTAMPTZ,
    UNIQUE (user_id, dedup_key)
);
CREATE INDEX IF NOT EXISTS ix_notifications_user ON notifications (user_id, created_at DESC);

ALTER TABLE trading_session_activity DROP CONSTRAINT IF EXISTS trading_session_activity_event_type_check;
ALTER TABLE trading_session_activity ADD CONSTRAINT trading_session_activity_event_type_check CHECK (event_type IN (
    'started', 'paused', 'resumed', 'stopped', 'order_skipped',
    'stopping', 'order_sent', 'order_open', 'order_filled', 'order_rejected', 'order_unknown',
    'order_not_placed', 'order_canceled', 'candle_skipped', 'auto_paused',
    'order_rejected_risk', 'emergency_stop', 'emergency_cleared', 'reconciliation'
));

GRANT SELECT, INSERT, UPDATE ON reconciliation_runs, worker_heartbeat, notifications TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE reconciliation_runs_id_seq, notifications_id_seq TO stratforge_app;

COMMIT;
