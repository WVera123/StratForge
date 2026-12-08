-- Run once on the existing database, after 2026-12-07_spread_estimate.sql.
-- Phase 1a of the authentication (research document 8.6): login data on users,
-- refresh tokens and the auth event log.
--
-- Run it as the owner of the tables, then run 2026-12-07_auth_grants.sql so the
-- API's role (stratforge_app) can use the new tables.
--
-- Existing users keep their id, strategies and sessions. They have no email or
-- password yet; give one a login with:
--     uv run python src/tradingplatform/backend/scripts/create_user.py --claim-user-id 1

BEGIN;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS email VARCHAR(254),
    ADD COLUMN IF NOT EXISTS password_hash TEXT,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMPTZ;

CREATE UNIQUE INDEX IF NOT EXISTS users_email_key ON users (email);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    family_id UUID NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    replaced_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS refresh_tokens_family_idx ON refresh_tokens (family_id);

CREATE TABLE IF NOT EXISTS auth_events (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    email VARCHAR(254),
    event VARCHAR(40) NOT NULL,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS auth_events_failed_email_idx ON auth_events (email, created_at) WHERE event = 'login_failed';
CREATE INDEX IF NOT EXISTS auth_events_failed_ip_idx ON auth_events (ip_address, created_at) WHERE event = 'login_failed';

COMMIT;
