-- Run once on the existing database, after 2026-12-10_at_poc_phase4d.sql.
-- Automated Trading for every strategy principle (research document 6.2.2,
-- AT-12): a short goes through Kraken spot margin. The order stores the
-- leverage it was sent with, and whether it may only reduce a position.
--
-- Run it as the owner of the tables. Paper orders keep NULL and false.

BEGIN;

ALTER TABLE trading_orders
    ADD COLUMN IF NOT EXISTS leverage SMALLINT CHECK (leverage IS NULL OR leverage >= 2),
    ADD COLUMN IF NOT EXISTS reduce_only BOOLEAN NOT NULL DEFAULT FALSE;

-- The margin fees of a closed short are logged as activity (6.2.2).
ALTER TABLE trading_session_activity DROP CONSTRAINT IF EXISTS trading_session_activity_event_type_check;
ALTER TABLE trading_session_activity ADD CONSTRAINT trading_session_activity_event_type_check CHECK (event_type IN (
    'started', 'paused', 'resumed', 'stopped', 'order_skipped',
    'stopping', 'order_sent', 'order_open', 'order_filled', 'order_rejected', 'order_unknown',
    'order_not_placed', 'order_canceled', 'candle_skipped', 'auto_paused',
    'order_rejected_risk', 'emergency_stop', 'emergency_cleared', 'reconciliation', 'margin_fee'
));

COMMIT;
