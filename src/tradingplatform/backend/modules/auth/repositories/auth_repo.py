from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database import engine
from modules.auth.errors import EmailTakenError

USER_COLUMNS = (
    "id, name, email, password_hash, totp_secret_encrypted, totp_pending_secret_encrypted, "
    "totp_enabled_at, totp_last_used_step"
)


class AuthRepository:
    def get_user_by_email(self, email: str) -> dict | None:
        query = text(f"SELECT {USER_COLUMNS} FROM users WHERE email = :email")
        with engine.connect() as connection:
            row = connection.execute(query, {"email": email}).mappings().first()
        return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict | None:
        query = text(f"SELECT {USER_COLUMNS} FROM users WHERE id = :user_id")
        with engine.connect() as connection:
            row = connection.execute(query, {"user_id": user_id}).mappings().first()
        return dict(row) if row else None

    def create_user(self, name: str, email: str, password_hash: str) -> dict:
        query = text(f"""
            INSERT INTO users (name, email, password_hash)
            VALUES (:name, :email, :password_hash)
            RETURNING {USER_COLUMNS}
        """)
        try:
            with engine.begin() as connection:
                row = connection.execute(
                    query,
                    {"name": name, "email": email, "password_hash": password_hash},
                ).mappings().one()
        except IntegrityError as error:
            raise EmailTakenError("An account with this email address already exists.") from error
        return dict(row)

    def update_password_hash(self, user_id: int, password_hash: str) -> None:
        query = text("UPDATE users SET password_hash = :password_hash WHERE id = :user_id")
        with engine.begin() as connection:
            connection.execute(query, {"user_id": user_id, "password_hash": password_hash})

    def set_last_login(self, user_id: int, now: datetime) -> None:
        query = text("UPDATE users SET last_login_at = :now WHERE id = :user_id")
        with engine.begin() as connection:
            connection.execute(query, {"user_id": user_id, "now": now})

    def insert_refresh_token(
        self, user_id: int, family_id: str, token_hash: str, now: datetime, expires_at: datetime,
        mfa_verified_at: datetime | None = None,
    ) -> None:
        query = text("""
            INSERT INTO refresh_tokens (user_id, family_id, token_hash, created_at, expires_at, mfa_verified_at)
            VALUES (:user_id, :family_id, :token_hash, :now, :expires_at, :mfa_verified_at)
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "user_id": user_id, "family_id": family_id, "token_hash": token_hash,
                "now": now, "expires_at": expires_at, "mfa_verified_at": mfa_verified_at,
            })

    def get_refresh_token(self, token_hash: str) -> dict | None:
        query = text("""
            SELECT id, user_id, family_id::text AS family_id, created_at, expires_at, replaced_at, revoked_at,
                   mfa_verified_at
            FROM refresh_tokens
            WHERE token_hash = :token_hash
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {"token_hash": token_hash}).mappings().first()
        return dict(row) if row else None

    def rotate_refresh_token(
        self, old_token_id: int, user_id: int, family_id: str, new_token_hash: str,
        now: datetime, expires_at: datetime, mfa_verified_at: datetime | None = None,
    ) -> bool:
        # Marks the old token as replaced and stores the new one in one
        # transaction. The conditional UPDATE makes sure only one of two
        # simultaneous refresh requests can win.
        with engine.begin() as connection:
            replaced = connection.execute(text("""
                UPDATE refresh_tokens SET replaced_at = :now
                WHERE id = :id AND replaced_at IS NULL AND revoked_at IS NULL
                RETURNING id
            """), {"id": old_token_id, "now": now}).first()

            if replaced is None:
                return False

            connection.execute(text("""
                INSERT INTO refresh_tokens (user_id, family_id, token_hash, created_at, expires_at, mfa_verified_at)
                VALUES (:user_id, :family_id, :token_hash, :now, :expires_at, :mfa_verified_at)
            """), {
                "user_id": user_id, "family_id": family_id, "token_hash": new_token_hash,
                "now": now, "expires_at": expires_at, "mfa_verified_at": mfa_verified_at,
            })
        return True

    def revoke_family(self, family_id: str, now: datetime) -> None:
        query = text("""
            UPDATE refresh_tokens SET revoked_at = :now
            WHERE family_id = CAST(:family_id AS uuid) AND revoked_at IS NULL
        """)
        with engine.begin() as connection:
            connection.execute(query, {"family_id": family_id, "now": now})

    def record_event(
        self, event: str, now: datetime, user_id: int | None = None,
        email: str | None = None, ip_address: str | None = None,
    ) -> None:
        query = text("""
            INSERT INTO auth_events (user_id, email, event, ip_address, created_at)
            VALUES (:user_id, :email, :event, CAST(:ip_address AS inet), :now)
        """)
        with engine.begin() as connection:
            connection.execute(query, {
                "user_id": user_id, "email": email, "event": event,
                "ip_address": ip_address, "now": now,
            })

    def count_failed_logins(self, since: datetime, email: str | None = None, ip_address: str | None = None) -> int:
        if email is not None:
            condition, params = "email = :email", {"email": email}
        else:
            condition, params = "ip_address = CAST(:ip_address AS inet)", {"ip_address": ip_address}

        query = text(f"""
            SELECT COUNT(*) FROM auth_events
            WHERE event = 'login_failed' AND created_at >= :since AND {condition}
        """)
        with engine.connect() as connection:
            return int(connection.execute(query, {"since": since, **params}).scalar_one())

    def count_events_by_ip(self, events: tuple[str, ...], since: datetime, ip_address: str) -> int:
        query = text("""
            SELECT COUNT(*) FROM auth_events
            WHERE event = ANY(:events) AND created_at >= :since AND ip_address = CAST(:ip_address AS inet)
        """)
        with engine.connect() as connection:
            return int(connection.execute(
                query, {"events": list(events), "since": since, "ip_address": ip_address}
            ).scalar_one())

    def revoke_other_families(self, user_id: int, keep_family_id: str | None, now: datetime) -> None:
        query = text("""
            UPDATE refresh_tokens SET revoked_at = :now
            WHERE user_id = :user_id AND revoked_at IS NULL
              AND (CAST(:keep AS uuid) IS NULL OR family_id <> CAST(:keep AS uuid))
        """)
        with engine.begin() as connection:
            connection.execute(query, {"user_id": user_id, "keep": keep_family_id, "now": now})

    def set_family_mfa_verified(self, family_id: str, now: datetime) -> None:
        query = text("""
            UPDATE refresh_tokens SET mfa_verified_at = :now
            WHERE family_id = CAST(:family_id AS uuid) AND revoked_at IS NULL
        """)
        with engine.begin() as connection:
            connection.execute(query, {"family_id": family_id, "now": now})

    def count_failed_events(self, event: str, since: datetime, user_id: int) -> int:
        query = text("""
            SELECT COUNT(*) FROM auth_events
            WHERE event = :event AND user_id = :user_id AND created_at >= :since
        """)
        with engine.connect() as connection:
            return int(connection.execute(query, {"event": event, "user_id": user_id, "since": since}).scalar_one())

    def set_pending_totp(self, user_id: int, encrypted_secret: str) -> None:
        query = text("UPDATE users SET totp_pending_secret_encrypted = :secret WHERE id = :user_id")
        with engine.begin() as connection:
            connection.execute(query, {"user_id": user_id, "secret": encrypted_secret})

    def enable_totp(
        self, user_id: int, encrypted_secret: str, now: datetime, used_step: int, recovery_code_hashes: list[str]
    ) -> None:
        with engine.begin() as connection:
            connection.execute(text("""
                UPDATE users SET totp_secret_encrypted = :secret, totp_pending_secret_encrypted = NULL,
                       totp_enabled_at = :now, totp_last_used_step = :step
                WHERE id = :user_id
            """), {"user_id": user_id, "secret": encrypted_secret, "now": now, "step": used_step})
            self._replace_recovery_codes(connection, user_id, recovery_code_hashes)

    def claim_totp_step(self, user_id: int, step: int) -> bool:
        # Conditional update so one code can never be accepted twice, also
        # not by two requests at the same moment.
        query = text("""
            UPDATE users SET totp_last_used_step = :step
            WHERE id = :user_id AND (totp_last_used_step IS NULL OR totp_last_used_step < :step)
            RETURNING id
        """)
        with engine.begin() as connection:
            return connection.execute(query, {"user_id": user_id, "step": step}).first() is not None

    def replace_recovery_codes(self, user_id: int, recovery_code_hashes: list[str]) -> None:
        with engine.begin() as connection:
            self._replace_recovery_codes(connection, user_id, recovery_code_hashes)

    def _replace_recovery_codes(self, connection, user_id: int, recovery_code_hashes: list[str]) -> None:
        connection.execute(text("DELETE FROM recovery_codes WHERE user_id = :user_id"), {"user_id": user_id})
        if recovery_code_hashes:
            connection.execute(
                text("INSERT INTO recovery_codes (user_id, code_hash) VALUES (:user_id, :code_hash)"),
                [{"user_id": user_id, "code_hash": code_hash} for code_hash in recovery_code_hashes],
            )

    def list_unused_recovery_codes(self, user_id: int) -> list[dict]:
        query = text("SELECT id, code_hash FROM recovery_codes WHERE user_id = :user_id AND used_at IS NULL")
        with engine.connect() as connection:
            return [dict(row) for row in connection.execute(query, {"user_id": user_id}).mappings()]

    def use_recovery_code(self, code_id: int, now: datetime) -> bool:
        query = text("""
            UPDATE recovery_codes SET used_at = :now
            WHERE id = :id AND used_at IS NULL
            RETURNING id
        """)
        with engine.begin() as connection:
            return connection.execute(query, {"id": code_id, "now": now}).first() is not None
