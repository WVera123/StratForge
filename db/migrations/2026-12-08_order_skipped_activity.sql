-- Run once on the existing database, after 2026-12-07_auth_grants.sql.
-- Paper-trading orders below Kraken's minimum order are not placed; they are
-- logged as an 'order_skipped' activity so the frontend can warn the user.

BEGIN;

ALTER TABLE paper_session_activity DROP CONSTRAINT IF EXISTS paper_session_activity_event_type_check;

ALTER TABLE paper_session_activity
    ADD CONSTRAINT paper_session_activity_event_type_check CHECK (
        event_type IN ('started', 'paused', 'resumed', 'stopped', 'order_skipped')
    );

COMMIT;
