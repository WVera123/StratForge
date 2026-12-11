-- Run once on the existing database, after 2026-12-10_at_poc_phase4.sql.
-- Automated Trading Proof of Concept, phase 4c (research document 6.5.2 to
-- 6.5.4 and 8.4): the limits of a live session, the emergency stop, and the
-- activity of the Risk Manager.
--
-- Run it as the owner of the tables. Paper sessions do not change.

BEGIN;

-- 'emergency_stopped' is 17 characters.
ALTER TABLE trading_sessions ALTER COLUMN status TYPE VARCHAR(20);
ALTER TABLE trading_sessions DROP CONSTRAINT IF EXISTS trading_sessions_status_check;
ALTER TABLE trading_sessions ADD CONSTRAINT trading_sessions_status_check
    CHECK (status IN ('running', 'paused', 'stopping', 'stopped', 'emergency_stopped'));

-- The limits the user confirmed when starting (6.5.2), and the equity at the
-- start of the UTC day for the daily loss limit.
ALTER TABLE trading_sessions
    ADD COLUMN IF NOT EXISTS risk_limits JSONB,
    ADD COLUMN IF NOT EXISTS risk_state JSONB;

-- The emergency stop per user (6.5.4). Set by the API in one transaction,
-- so it also works while the worker is down.
CREATE TABLE IF NOT EXISTS user_risk_settings (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    emergency_level SMALLINT CHECK (emergency_level IN (1, 2)),
    emergency_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE trading_session_activity DROP CONSTRAINT IF EXISTS trading_session_activity_event_type_check;
ALTER TABLE trading_session_activity ADD CONSTRAINT trading_session_activity_event_type_check CHECK (event_type IN (
    'started', 'paused', 'resumed', 'stopped', 'order_skipped',
    'stopping', 'order_sent', 'order_open', 'order_filled', 'order_rejected', 'order_unknown',
    'order_not_placed', 'order_canceled', 'candle_skipped', 'auto_paused',
    'order_rejected_risk', 'emergency_stop', 'emergency_cleared'
));

GRANT SELECT, INSERT, UPDATE ON user_risk_settings TO stratforge_app;

COMMIT;
