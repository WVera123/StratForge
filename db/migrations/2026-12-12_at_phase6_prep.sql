-- Run once on the existing database, after 2026-12-11_at_margin_orders.sql.
-- Preparation of the practical test (research document 6.5.10, phase 6).
--
-- Run it as the owner of the tables.

BEGIN;

-- RISK-27: the worker records the version of its code in the heartbeat. The
-- API starts or resumes no live session while its own version differs.
ALTER TABLE worker_heartbeat ADD COLUMN IF NOT EXISTS version VARCHAR(64);

-- AT-14 (6.6.2): every live session gets a shadow session in Paper Trading
-- with the same strategy, parameters and settings snapshot. The shadow is a
-- paper session that points to its live session; it is hidden from the
-- Paper Trading page and follows the live session's status.
ALTER TABLE trading_sessions
    ADD COLUMN IF NOT EXISTS shadow_of_session_id BIGINT REFERENCES trading_sessions(id) ON DELETE CASCADE;
CREATE UNIQUE INDEX IF NOT EXISTS ux_trading_sessions_shadow_of
    ON trading_sessions (shadow_of_session_id) WHERE shadow_of_session_id IS NOT NULL;

COMMIT;
