-- Run once on the existing database, after 2026-12-12_at_phase6_prep.sql.
-- A strategy keeps its own position sizing and allocation, so they no longer
-- reset to "fixed" / 100% when the strategy is reopened or saved as a copy.
--
-- Run it as the owner of the tables.

BEGIN;

ALTER TABLE strategies
    ADD COLUMN IF NOT EXISTS position_sizing VARCHAR(20) NOT NULL DEFAULT 'fixed',
    ADD COLUMN IF NOT EXISTS position_allocation FLOAT NOT NULL DEFAULT 1.0;

COMMIT;
