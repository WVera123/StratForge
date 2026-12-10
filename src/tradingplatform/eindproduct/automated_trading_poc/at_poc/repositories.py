import json
from datetime import datetime

from sqlalchemy import text

from database import engine

# Tables from db/migrations/2026-12-10_at_poc_phase3.sql.


def _json(value) -> str | None:
    return None if value is None else json.dumps(value, default=str)


class CredentialRepository:
    def get_status(self, user_id: int) -> dict | None:
        query = text("""
            SELECT user_id, exchange, key_suffix, permissions, linked_at
            FROM exchange_credentials
            WHERE user_id = :user_id
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {"user_id": user_id}).mappings().first()
        return dict(row) if row else None

    def get_encrypted(self, user_id: int) -> str | None:
        query = text("SELECT encrypted_credentials FROM exchange_credentials WHERE user_id = :user_id")
        with engine.connect() as connection:
            return connection.execute(query, {"user_id": user_id}).scalar()

    def save(self, user_id: int, key_suffix: str, encrypted: str, permissions: dict, now: datetime) -> None:
        # One linked Kraken account per user; linking again replaces the key.
        query = text("""
            INSERT INTO exchange_credentials (user_id, exchange, key_suffix, encrypted_credentials, permissions, linked_at)
            VALUES (:user_id, 'kraken', :key_suffix, :encrypted, CAST(:permissions AS JSONB), :now)
            ON CONFLICT (user_id) DO UPDATE SET
                key_suffix = EXCLUDED.key_suffix,
                encrypted_credentials = EXCLUDED.encrypted_credentials,
                permissions = EXCLUDED.permissions,
                linked_at = EXCLUDED.linked_at
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "user_id": user_id, "key_suffix": key_suffix, "encrypted": encrypted,
                "permissions": _json(permissions), "now": now,
            })

    def delete(self, user_id: int) -> bool:
        query = text("DELETE FROM exchange_credentials WHERE user_id = :user_id")
        with engine.begin() as connection:
            return connection.execute(query, {"user_id": user_id}).rowcount > 0


class JobRepository:
    # Jobs are how the API asks the worker for something that needs the
    # decrypted key: only the worker has the private key (ATN-05).
    def create(self, user_id: int, kind: str, params: dict) -> int:
        query = text("""
            INSERT INTO exchange_jobs (user_id, kind, params)
            VALUES (:user_id, :kind, CAST(:params AS JSONB))
            RETURNING id
        """)
        with engine.begin() as connection:
            return connection.execute(query, {"user_id": user_id, "kind": kind, "params": _json(params)}).scalar_one()

    def get(self, job_id: int, user_id: int) -> dict | None:
        query = text("""
            SELECT id, kind, params, status, result, error, created_at, finished_at
            FROM exchange_jobs
            WHERE id = :job_id AND user_id = :user_id
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {"job_id": job_id, "user_id": user_id}).mappings().first()
        return dict(row) if row else None

    def claim_next(self) -> dict | None:
        query = text("""
            UPDATE exchange_jobs SET status = 'running', started_at = now()
            WHERE id = (
                SELECT id FROM exchange_jobs
                WHERE status = 'queued'
                ORDER BY id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id, user_id, kind, params, created_at
        """)
        with engine.begin() as connection:
            row = connection.execute(query).mappings().first()
        return dict(row) if row else None

    def finish(self, job_id: int, result: dict | None = None, error: str | None = None) -> None:
        query = text("""
            UPDATE exchange_jobs
            SET status = :status, result = CAST(:result AS JSONB), error = :error, finished_at = now()
            WHERE id = :job_id
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "job_id": job_id, "status": "failed" if error else "done",
                "result": _json(result), "error": error,
            })


class ApiLogRepository:
    # Raw Kraken requests and responses without key and signature (RISK-19).
    def insert(self, user_id: int | None, entry: dict) -> None:
        query = text("""
            INSERT INTO exchange_api_log
                (user_id, endpoint, request_params, http_status, response, error, started_at, finished_at)
            VALUES
                (:user_id, :endpoint, CAST(:request_params AS JSONB), :http_status, CAST(:response AS JSONB),
                 :error, :started_at, :finished_at)
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "user_id": user_id,
                "endpoint": entry["endpoint"],
                "request_params": _json(entry["request_params"]),
                "http_status": entry["http_status"],
                "response": _json(entry["response"]),
                "error": entry["error"],
                "started_at": entry["started_at"],
                "finished_at": entry["finished_at"],
            })
