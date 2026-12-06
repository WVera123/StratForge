-- Run once on the existing database (Oracle server), after 2026-12-06_bid_ask_execution.sql.
-- Adds the spread settings and the per-minute spread statistics recorded by the market-data worker.

BEGIN;

ALTER TABLE settings
    ADD COLUMN IF NOT EXISTS spread_mode VARCHAR(16) NOT NULL DEFAULT 'observed',
    ADD COLUMN IF NOT EXISTS spread FLOAT NOT NULL DEFAULT 0.0;

ALTER TABLE settings DROP CONSTRAINT IF EXISTS settings_spread_mode_check;
ALTER TABLE settings
    ADD CONSTRAINT settings_spread_mode_check CHECK (spread_mode IN ('observed', 'fixed'));

CREATE TABLE IF NOT EXISTS market_spread_stats (
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    bucket_start TIMESTAMPTZ NOT NULL,
    avg_spread_bps DOUBLE PRECISION NOT NULL,
    max_spread_bps DOUBLE PRECISION NOT NULL,
    samples INTEGER NOT NULL,
    PRIMARY KEY (instrument_id, bucket_start)
);

COMMIT;
