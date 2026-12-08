-- Run once, after 2026-12-07_auth_grants.sql, as the owner of the tables.
-- Phase 1b of the authentication (research document 8.6): two-factor
-- authentication with an authenticator app (TOTP) and recovery codes.

BEGIN;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS totp_secret_encrypted TEXT,
    ADD COLUMN IF NOT EXISTS totp_pending_secret_encrypted TEXT,
    ADD COLUMN IF NOT EXISTS totp_enabled_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS totp_last_used_step BIGINT;

ALTER TABLE refresh_tokens
    ADD COLUMN IF NOT EXISTS mfa_verified_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS recovery_codes (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    used_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS recovery_codes_user_idx ON recovery_codes (user_id);

GRANT SELECT, INSERT, UPDATE, DELETE ON recovery_codes TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE recovery_codes_id_seq TO stratforge_app;

COMMIT;
