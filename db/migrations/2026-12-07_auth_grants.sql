-- Run once, after 2026-12-07_auth.sql, as the owner of the tables (the account
-- that ran the migration). Gives the API's database role access to the auth
-- tables. Least privilege: the API never deletes from these tables, and the
-- auth_events log can only be appended to.

BEGIN;

GRANT SELECT, INSERT, UPDATE ON users TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE users_id_seq TO stratforge_app;

GRANT SELECT, INSERT, UPDATE ON refresh_tokens TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE refresh_tokens_id_seq TO stratforge_app;

GRANT SELECT, INSERT ON auth_events TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE auth_events_id_seq TO stratforge_app;

COMMIT;
