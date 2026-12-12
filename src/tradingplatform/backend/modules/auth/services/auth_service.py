import ipaddress
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from modules.auth.config import (
    LOGIN_WINDOW_MINUTES,
    MAX_FAILED_LOGINS_PER_ACCOUNT,
    MAX_FAILED_LOGINS_PER_IP,
    MAX_FAILED_MFA_PER_ACCOUNT,
    MAX_REGISTRATIONS_PER_IP,
    REFRESH_REUSE_GRACE_SECONDS,
    REFRESH_TOKEN_IDLE_MINUTES,
    REFRESH_TOKEN_MAX_HOURS,
)
from modules.auth.errors import (
    AuthError,
    IncorrectSecretError,
    InvalidCredentialsError,
    InvalidTokenError,
    PasswordPolicyError,
    TooManyAttemptsError,
    TwoFactorStateError,
)
from modules.auth.services import password_service, token_service, totp_service

INVALID_LOGIN_MESSAGE = "Incorrect email address or password."
INVALID_SESSION_MESSAGE = "Your session has ended. Please log in again."
INVALID_CODE_MESSAGE = "Incorrect code. Enter the current code from your authenticator app, or a recovery code."
TOO_MANY_MESSAGE = f"Too many failed attempts. Try again in {LOGIN_WINDOW_MINUTES} minutes."


@dataclass
class AuthResult:
    user: dict
    access_token: str
    refresh_token: str | None = None


@dataclass
class MfaChallenge:
    mfa_token: str


@dataclass
class TotpSetup:
    secret: str
    otpauth_uri: str
    qr_svg: str


@dataclass
class TotpEnabled:
    access_token: str
    recovery_codes: list[str] = field(default_factory=list)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _valid_ip(ip_address: str | None) -> str | None:
    try:
        return str(ipaddress.ip_address(ip_address)) if ip_address else None
    except ValueError:
        return None


def has_two_factor(user: dict) -> bool:
    return user.get("totp_enabled_at") is not None and user.get("totp_secret_encrypted") is not None


def public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "two_factor_enabled": has_two_factor(user),
    }


class AuthService:
    def __init__(self, repository=None, clock: Callable[[], datetime] | None = None):
        if repository is None:
            from modules.auth.repositories.auth_repo import AuthRepository
            repository = AuthRepository()

        self.repository = repository
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    # Registration and login

    def register(self, name: str, email: str, password: str, ip_address: str | None = None) -> AuthResult:
        email = normalize_email(email)
        name = name.strip()
        ip_address = _valid_ip(ip_address)
        now = self.clock()

        if ip_address:
            since = now - timedelta(minutes=LOGIN_WINDOW_MINUTES)
            attempts = self.repository.count_events_by_ip(("register", "register_failed"), since, ip_address)
            if attempts >= MAX_REGISTRATIONS_PER_IP:
                raise TooManyAttemptsError(TOO_MANY_MESSAGE)

        try:
            password_service.validate_new_password(password, email=email, name=name)
            user = self.repository.create_user(name, email, password_service.hash_password(password))
        except AuthError:
            self.repository.record_event("register_failed", now, email=email, ip_address=ip_address)
            raise

        self.repository.record_event("register", now, user_id=user["id"], email=email, ip_address=ip_address)
        return self._start_session(user, now)

    def login(self, email: str, password: str, ip_address: str | None = None) -> AuthResult | MfaChallenge:
        email = normalize_email(email)
        ip_address = _valid_ip(ip_address)
        now = self.clock()

        self._check_login_rate_limit(email, ip_address, now)

        user = self.repository.get_user_by_email(email)
        password_hash = user["password_hash"] if user else None

        if not password_service.verify_password(password_hash, password):
            self.repository.record_event(
                "login_failed", now, user_id=user["id"] if user else None, email=email, ip_address=ip_address
            )
            raise InvalidCredentialsError(INVALID_LOGIN_MESSAGE)

        if password_service.needs_rehash(password_hash):
            self.repository.update_password_hash(user["id"], password_service.hash_password(password))

        if has_two_factor(user):
            # Password is correct, but no session yet: the second factor follows.
            self.repository.record_event("login_password_ok", now, user_id=user["id"], email=email, ip_address=ip_address)
            return MfaChallenge(token_service.create_mfa_token(user["id"], now))

        # No 2FA yet (new or older account): the session only gives access to
        # the 2FA setup, see get_current_user_id.
        self.repository.record_event("login", now, user_id=user["id"], email=email, ip_address=ip_address)
        return self._start_session(user, now)

    def complete_mfa_login(self, mfa_token: str, code: str, ip_address: str | None = None) -> AuthResult:
        now = self.clock()
        claims = token_service.decode_mfa_token(mfa_token, now)
        user = self.repository.get_user_by_id(int(claims["sub"]))

        if user is None or not has_two_factor(user):
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        self._verify_second_factor(user, code, now, ip_address)
        self.repository.record_event("login", now, user_id=user["id"], email=user["email"], ip_address=_valid_ip(ip_address))
        return self._start_session(user, now, mfa_verified_at=now)

    # Sessions

    def refresh(self, refresh_token: str | None) -> AuthResult:
        now = self.clock()
        stored = self.repository.get_refresh_token(token_service.hash_refresh_token(refresh_token or ""))

        if stored is None or stored["revoked_at"] is not None:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        if stored["replaced_at"] is not None:
            if now - stored["replaced_at"] > timedelta(seconds=REFRESH_REUSE_GRACE_SECONDS):
                # An old token came back: someone else may hold a copy, so the
                # whole login session is ended (refresh token reuse detection).
                self.repository.revoke_family(stored["family_id"], now)
                self.repository.record_event("refresh_reuse", now, user_id=stored["user_id"])
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        idle_limit = stored["created_at"] + timedelta(minutes=REFRESH_TOKEN_IDLE_MINUTES)

        if now >= stored["expires_at"] or now >= idle_limit:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        user = self.repository.get_user_by_id(stored["user_id"])

        if user is None:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        mfa_verified_at = stored.get("mfa_verified_at")
        new_token = token_service.new_refresh_token()
        rotated = self.repository.rotate_refresh_token(
            stored["id"], user["id"], stored["family_id"],
            token_service.hash_refresh_token(new_token), now, stored["expires_at"], mfa_verified_at,
        )

        if not rotated:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        return AuthResult(
            public_user(user),
            token_service.create_access_token(user["id"], now, mfa_at=mfa_verified_at),
            new_token,
        )

    def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return

        stored = self.repository.get_refresh_token(token_service.hash_refresh_token(refresh_token))

        if stored is not None:
            now = self.clock()
            self.repository.revoke_family(stored["family_id"], now)
            self.repository.record_event("logout", now, user_id=stored["user_id"])

    def reauthenticate(self, user_id: int, refresh_token: str | None, code: str, ip_address: str | None = None) -> AuthResult:
        # Step-up: a fresh 2FA check inside an existing session, before a
        # sensitive action (AUTH-06).
        user = self._require_user(user_id)
        stored = self._require_own_session(user_id, refresh_token)

        if not has_two_factor(user):
            raise TwoFactorStateError("Two-factor authentication is not enabled for this account.")

        now = self.clock()
        self._verify_second_factor(user, code, now, ip_address)
        self.repository.set_family_mfa_verified(stored["family_id"], now)
        self.repository.record_event("reauth", now, user_id=user_id, ip_address=_valid_ip(ip_address))
        return AuthResult(public_user(user), token_service.create_access_token(user_id, now, mfa_at=now))

    # Account

    def get_user(self, user_id: int) -> dict:
        user = self._require_user(user_id)
        result = public_user(user)
        result["recovery_codes_left"] = (
            len(self.repository.list_unused_recovery_codes(user_id)) if has_two_factor(user) else None
        )
        return result

    def change_password(
        self, user_id: int, refresh_token: str | None, current_password: str, new_password: str,
        code: str | None = None, ip_address: str | None = None,
    ) -> None:
        user = self._require_user(user_id)
        stored = self._require_own_session(user_id, refresh_token)
        now = self.clock()

        self._verify_password_for_change(user, current_password, now, ip_address)

        if has_two_factor(user):
            self._verify_second_factor(user, code or "", now, ip_address)

        if new_password == current_password:
            raise PasswordPolicyError("The new password must be different from the current one.")

        password_service.validate_new_password(new_password, email=user["email"], name=user["name"])
        self.repository.update_password_hash(user_id, password_service.hash_password(new_password))

        # Other devices are logged out; this one stays logged in.
        self.repository.revoke_other_families(user_id, stored["family_id"], now)
        self.repository.record_event("password_changed", now, user_id=user_id, ip_address=_valid_ip(ip_address))

    # Two-factor authentication

    def start_totp_setup(self, user_id: int) -> TotpSetup:
        user = self._require_user(user_id)

        if has_two_factor(user):
            raise TwoFactorStateError("Two-factor authentication is already enabled.")

        secret = totp_service.new_secret()
        self.repository.set_pending_totp(user_id, totp_service.encrypt_secret(secret))
        uri = totp_service.provisioning_uri(secret, user["email"])
        return TotpSetup(secret=secret, otpauth_uri=uri, qr_svg=totp_service.qr_svg(uri))

    def enable_totp(self, user_id: int, refresh_token: str | None, code: str, ip_address: str | None = None) -> TotpEnabled:
        user = self._require_user(user_id)
        stored = self._require_own_session(user_id, refresh_token)

        if has_two_factor(user):
            raise TwoFactorStateError("Two-factor authentication is already enabled.")

        if not user.get("totp_pending_secret_encrypted"):
            raise TwoFactorStateError("Start the setup first.")

        now = self.clock()
        self._check_mfa_rate_limit(user_id, now)

        encrypted = user["totp_pending_secret_encrypted"]
        step = totp_service.verify_totp(totp_service.decrypt_secret(encrypted), code, now, None)

        if step is None:
            self.repository.record_event("mfa_failed", now, user_id=user_id, ip_address=_valid_ip(ip_address))
            raise IncorrectSecretError("Incorrect code. Check that the time on your phone is set automatically.")

        recovery_codes = totp_service.new_recovery_codes()
        self.repository.enable_totp(
            user_id, encrypted, now, step, [totp_service.hash_recovery_code(c) for c in recovery_codes]
        )
        self.repository.set_family_mfa_verified(stored["family_id"], now)
        self.repository.record_event("2fa_enabled", now, user_id=user_id, ip_address=_valid_ip(ip_address))
        return TotpEnabled(token_service.create_access_token(user_id, now, mfa_at=now), recovery_codes)

    def regenerate_recovery_codes(self, user_id: int, code: str, ip_address: str | None = None) -> list[str]:
        user = self._require_user(user_id)

        if not has_two_factor(user):
            raise TwoFactorStateError("Two-factor authentication is not enabled.")

        now = self.clock()
        self._verify_second_factor(user, code, now, ip_address)
        recovery_codes = totp_service.new_recovery_codes()
        self.repository.replace_recovery_codes(user_id, [totp_service.hash_recovery_code(c) for c in recovery_codes])
        self.repository.record_event("recovery_codes_regenerated", now, user_id=user_id, ip_address=_valid_ip(ip_address))
        return recovery_codes

    # Helpers

    def _require_user(self, user_id: int) -> dict:
        user = self.repository.get_user_by_id(user_id)

        if user is None:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        return user

    def _require_own_session(self, user_id: int, refresh_token: str | None) -> dict:
        stored = self.repository.get_refresh_token(token_service.hash_refresh_token(refresh_token or ""))

        if stored is None or stored["user_id"] != user_id or stored["revoked_at"] is not None:
            raise InvalidTokenError(INVALID_SESSION_MESSAGE)

        return stored

    def _verify_password_for_change(self, user: dict, password: str, now: datetime, ip_address: str | None) -> None:
        # Counts towards the same lockout as the login form, so this endpoint
        # cannot be used to guess passwords either.
        self._check_login_rate_limit(user["email"], _valid_ip(ip_address), now)

        if not password_service.verify_password(user["password_hash"], password):
            self.repository.record_event(
                "login_failed", now, user_id=user["id"], email=user["email"], ip_address=_valid_ip(ip_address)
            )
            raise IncorrectSecretError("Your current password is incorrect.")

    def _verify_second_factor(self, user: dict, code: str, now: datetime, ip_address: str | None) -> None:
        self._check_mfa_rate_limit(user["id"], now)

        if self._accept_totp(user, code, now) or self._accept_recovery_code(user, code, now):
            return

        self.repository.record_event("mfa_failed", now, user_id=user["id"], ip_address=_valid_ip(ip_address))
        raise IncorrectSecretError(INVALID_CODE_MESSAGE)

    def _accept_totp(self, user: dict, code: str, now: datetime) -> bool:
        secret = totp_service.decrypt_secret(user["totp_secret_encrypted"])
        step = totp_service.verify_totp(secret, code, now, user.get("totp_last_used_step"))
        return step is not None and self.repository.claim_totp_step(user["id"], step)

    def _accept_recovery_code(self, user: dict, code: str, now: datetime) -> bool:
        if not totp_service.is_recovery_code_format(code):
            return False

        normalized = totp_service.normalize_code(code)

        for stored in self.repository.list_unused_recovery_codes(user["id"]):
            if password_service.verify_password(stored["code_hash"], normalized):
                if self.repository.use_recovery_code(stored["id"], now):
                    self.repository.record_event("recovery_code_used", now, user_id=user["id"])
                    return True
                return False

        return False

    def _check_login_rate_limit(self, email: str, ip_address: str | None, now: datetime) -> None:
        since = now - timedelta(minutes=LOGIN_WINDOW_MINUTES)

        if self.repository.count_failed_logins(since, email=email) >= MAX_FAILED_LOGINS_PER_ACCOUNT:
            raise TooManyAttemptsError(TOO_MANY_MESSAGE)

        if ip_address and self.repository.count_failed_logins(since, ip_address=ip_address) >= MAX_FAILED_LOGINS_PER_IP:
            raise TooManyAttemptsError(TOO_MANY_MESSAGE)

    def _check_mfa_rate_limit(self, user_id: int, now: datetime) -> None:
        since = now - timedelta(minutes=LOGIN_WINDOW_MINUTES)

        if self.repository.count_failed_events("mfa_failed", since, user_id) >= MAX_FAILED_MFA_PER_ACCOUNT:
            raise TooManyAttemptsError(TOO_MANY_MESSAGE)

    def _start_session(self, user: dict, now: datetime, mfa_verified_at: datetime | None = None) -> AuthResult:
        refresh_token = token_service.new_refresh_token()
        self.repository.insert_refresh_token(
            user["id"], str(uuid.uuid4()), token_service.hash_refresh_token(refresh_token),
            now, now + timedelta(hours=REFRESH_TOKEN_MAX_HOURS), mfa_verified_at,
        )
        self.repository.set_last_login(user["id"], now)
        return AuthResult(
            public_user(user),
            token_service.create_access_token(user["id"], now, mfa_at=mfa_verified_at),
            refresh_token,
        )
