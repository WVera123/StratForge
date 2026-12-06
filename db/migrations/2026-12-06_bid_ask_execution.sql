-- Run once on the existing database (Oracle server).
-- Adds bid/ask execution data and the live quote table.

BEGIN;

ALTER TABLE settings
    ADD COLUMN IF NOT EXISTS position_allocation FLOAT NOT NULL DEFAULT 100.0;

ALTER TABLE paper_orders
    ADD COLUMN IF NOT EXISTS bid NUMERIC(30,10),
    ADD COLUMN IF NOT EXISTS ask NUMERIC(30,10),
    ADD COLUMN IF NOT EXISTS price_source VARCHAR(16) NOT NULL DEFAULT 'candle';

CREATE TABLE IF NOT EXISTS market_quotes (
    instrument_id BIGINT PRIMARY KEY REFERENCES instruments(id),
    bid NUMERIC(30,10),
    ask NUMERIC(30,10),
    bid_qty NUMERIC(30,10),
    ask_qty NUMERIC(30,10),
    last NUMERIC(30,10),
    quoted_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMIT;
