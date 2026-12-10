-- Run once on the existing database, after 2026-12-08_order_skipped_activity.sql.
-- New settings rows get Kraken's highest spot fees (taker 0.80%, maker 0.40%,
-- 30-day volume under $ 2,500), so backtests and paper trading are never too
-- optimistic.
-- Saved settings of existing users are not changed.

BEGIN;

ALTER TABLE settings ALTER COLUMN taker_fee SET DEFAULT 0.8;
ALTER TABLE settings ALTER COLUMN maker_fee SET DEFAULT 0.4;

COMMIT;
