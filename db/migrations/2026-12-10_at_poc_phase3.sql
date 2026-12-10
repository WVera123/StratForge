-- Run once on the existing database, after 2026-12-09_default_taker_fee.sql.
-- Automated Trading Proof of Concept, phase 3 (research document 8.4 and
-- chapter 10): linked Kraken keys, jobs from the API to the worker, and the
-- log of raw Kraken requests.
--
-- Run it as the owner of the tables, then the GRANT block at the end gives the
-- API's role (stratforge_app) access.

BEGIN;

-- One Kraken key per user, encrypted with the public key: only the worker can
-- decrypt it (6.3.6, ATN-02). The frontend only ever sees key_suffix.
CREATE TABLE IF NOT EXISTS exchange_credentials (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    exchange VARCHAR(20) NOT NULL DEFAULT 'kraken',
    key_suffix VARCHAR(4) NOT NULL,
    encrypted_credentials TEXT NOT NULL,
    permissions JSONB NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Requests from the API that need the decrypted key (fee tier, validate an
-- order). Only the worker runs them (ATN-05).
CREATE TABLE IF NOT EXISTS exchange_jobs (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind VARCHAR(40) NOT NULL,
    params JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(16) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
    result JSONB,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_exchange_jobs_queued ON exchange_jobs (id) WHERE status = 'queued';

-- Raw Kraken requests and responses, without API key and signature (RISK-19).
CREATE TABLE IF NOT EXISTS exchange_api_log (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    endpoint VARCHAR(64) NOT NULL,
    request_params JSONB,
    http_status INTEGER,
    response JSONB,
    error TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_exchange_api_log_user ON exchange_api_log (user_id, started_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON exchange_credentials TO stratforge_app;
GRANT SELECT, INSERT, UPDATE ON exchange_jobs TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE exchange_jobs_id_seq TO stratforge_app;
GRANT SELECT, INSERT ON exchange_api_log TO stratforge_app;
GRANT USAGE, SELECT ON SEQUENCE exchange_api_log_id_seq TO stratforge_app;

COMMIT;
