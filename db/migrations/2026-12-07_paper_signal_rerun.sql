-- Run once on the existing database, after 2026-12-07_spread_estimate.sql.
-- Links every paper order to the candle evaluation (signal) that caused it,
-- and links a "Run again" session to the stopped session it was copied from.

BEGIN;

ALTER TABLE paper_orders
    ADD COLUMN IF NOT EXISTS signal_id BIGINT REFERENCES paper_candle_executions(id) ON DELETE SET NULL;

ALTER TABLE paper_sessions
    ADD COLUMN IF NOT EXISTS parent_session_id BIGINT REFERENCES paper_sessions(id) ON DELETE SET NULL;

COMMIT;
