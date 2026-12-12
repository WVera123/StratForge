# Tests for the authentication: password rules and hashing, access tokens,
# login rate limiting, refresh token rotation and reuse detection, the
# ownership checks on strategies (phase 1a), and two-factor authentication,
# recovery codes, step-up and password change (phase 1b).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v
#
# No database is needed: the database module is replaced by a stub.

import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters-long"
os.environ["TOTP_ENCRYPTION_KEY"] = "dGVzdC1rZXktZm9yLXRvdHAtdGVzdHMtb25seS0zMmI="

import jwt  # noqa: E402
import pyotp  # noqa: E402
from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.dependencies.auth import get_current_user_id, get_setup_user_id, require_recent_mfa  # noqa: E402
from modules.auth.errors import (  # noqa: E402
    EmailTakenError,
    InvalidCredentialsError,
    InvalidTokenError,
    PasswordPolicyError,
    TooManyAttemptsError,
    TwoFactorStateError,
)
from modules.auth.services import password_service, token_service  # noqa: E402
from modules.auth.services.auth_service import AuthResult, AuthService, MfaChallenge  # noqa: E402
from modules.strategy.services.strategy_service import StrategyService  # noqa: E402

GOOD_PASSWORD = "paper hands make slow gains"


class Clock:
    def __init__(self):
        self.now = datetime.now(timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


class FakeAuthRepository:
    def __init__(self):
        self.users = {}
        self.tokens = {}
        self.events = []

    def get_user_by_email(self, email):
        return next((dict(u) for u in self.users.values() if u["email"] == email), None)

    def get_user_by_id(self, user_id):
        user = self.users.get(user_id)
        return dict(user) if user else None

    def create_user(self, name, email, password_hash):
        if self.get_user_by_email(email):
            raise EmailTakenError("An account with this email address already exists.")
        user_id = len(self.users) + 1
        self.users[user_id] = {
            "id": user_id, "name": name, "email": email, "password_hash": password_hash,
            "totp_secret_encrypted": None, "totp_pending_secret_encrypted": None,
            "totp_enabled_at": None, "totp_last_used_step": None,
        }
        self.recovery_codes = getattr(self, "recovery_codes", [])
        return dict(self.users[user_id])

    def update_password_hash(self, user_id, password_hash):
        self.users[user_id]["password_hash"] = password_hash

    def set_last_login(self, user_id, now):
        self.users[user_id]["last_login_at"] = now

    def insert_refresh_token(self, user_id, family_id, token_hash, now, expires_at, mfa_verified_at=None):
        self.tokens[token_hash] = {
            "id": len(self.tokens) + 1, "user_id": user_id, "family_id": family_id,
            "created_at": now, "expires_at": expires_at, "replaced_at": None, "revoked_at": None,
            "mfa_verified_at": mfa_verified_at,
        }

    def get_refresh_token(self, token_hash):
        token = self.tokens.get(token_hash)
        return dict(token) if token else None

    def rotate_refresh_token(self, old_token_id, user_id, family_id, new_token_hash, now, expires_at, mfa_verified_at=None):
        old = next(t for t in self.tokens.values() if t["id"] == old_token_id)
        if old["replaced_at"] is not None or old["revoked_at"] is not None:
            return False
        old["replaced_at"] = now
        self.insert_refresh_token(user_id, family_id, new_token_hash, now, expires_at, mfa_verified_at)
        return True

    def revoke_family(self, family_id, now):
        for token in self.tokens.values():
            if token["family_id"] == family_id and token["revoked_at"] is None:
                token["revoked_at"] = now

    def record_event(self, event, now, user_id=None, email=None, ip_address=None):
        self.events.append({"event": event, "created_at": now, "user_id": user_id, "email": email, "ip_address": ip_address})

    def count_failed_logins(self, since, email=None, ip_address=None):
        return sum(
            1 for e in self.events
            if e["event"] == "login_failed" and e["created_at"] >= since
            and (e["email"] == email if email is not None else e["ip_address"] == ip_address)
        )

    def count_events_by_ip(self, events, since, ip_address):
        return sum(1 for e in self.events if e["event"] in events and e["created_at"] >= since and e["ip_address"] == ip_address)

    def count_failed_events(self, event, since, user_id):
        return sum(1 for e in self.events if e["event"] == event and e["user_id"] == user_id and e["created_at"] >= since)

    def revoke_other_families(self, user_id, keep_family_id, now):
        for token in self.tokens.values():
            if token["user_id"] == user_id and token["family_id"] != keep_family_id and token["revoked_at"] is None:
                token["revoked_at"] = now

    def set_family_mfa_verified(self, family_id, now):
        for token in self.tokens.values():
            if token["family_id"] == family_id and token["revoked_at"] is None:
                token["mfa_verified_at"] = now

    def set_pending_totp(self, user_id, encrypted_secret):
        self.users[user_id]["totp_pending_secret_encrypted"] = encrypted_secret

    def enable_totp(self, user_id, encrypted_secret, now, used_step, recovery_code_hashes):
        self.users[user_id].update({
            "totp_secret_encrypted": encrypted_secret, "totp_pending_secret_encrypted": None,
            "totp_enabled_at": now, "totp_last_used_step": used_step,
        })
        self.replace_recovery_codes(user_id, recovery_code_hashes)

    def claim_totp_step(self, user_id, step):
        last = self.users[user_id]["totp_last_used_step"]
        if last is not None and last >= step:
            return False
        self.users[user_id]["totp_last_used_step"] = step
        return True

    def replace_recovery_codes(self, user_id, recovery_code_hashes):
        self.recovery_codes = [c for c in getattr(self, "recovery_codes", []) if c["user_id"] != user_id]
        for code_hash in recovery_code_hashes:
            self.recovery_codes.append({"id": len(self.recovery_codes) + 1000, "user_id": user_id, "code_hash": code_hash, "used_at": None})

    def list_unused_recovery_codes(self, user_id):
        return [dict(c) for c in getattr(self, "recovery_codes", []) if c["user_id"] == user_id and c["used_at"] is None]

    def use_recovery_code(self, code_id, now):
        for code in self.recovery_codes:
            if code["id"] == code_id and code["used_at"] is None:
                code["used_at"] = now
                return True
        return False


def make_service():
    clock = Clock()
    repository = FakeAuthRepository()
    service = AuthService(repository=repository, clock=clock)
    return service, repository, clock


class PasswordPolicyTests(unittest.TestCase):
    def test_accepts_long_passphrase(self):
        password_service.validate_new_password(GOOD_PASSWORD, email="ann@example.com", name="Ann")

    def test_rejects_password_under_eight_characters(self):
        with self.assertRaises(PasswordPolicyError):
            password_service.validate_new_password("Sh0rt&!")

    def test_accepts_eight_characters_because_2fa_is_mandatory(self):
        password_service.validate_new_password("tulip mx")

    def test_rejects_too_long_password(self):
        with self.assertRaises(PasswordPolicyError):
            password_service.validate_new_password("a b c d e f g h " * 10)

    def test_rejects_blocklisted_password_case_insensitive(self):
        with self.assertRaises(PasswordPolicyError):
            password_service.validate_new_password("PasswordPassword")

    def test_rejects_common_short_passwords(self):
        for password in ("password1", "Wachtwoord123", "iloveyou"):
            with self.subTest(password=password), self.assertRaises(PasswordPolicyError):
                password_service.validate_new_password(password)

    def test_rejects_repeated_characters_and_sequences(self):
        for password in ("aaaaaaaaaaaaaaaaaaaa", "abababababababababab", "abcdefghijklmnopq", "9876543210987654"[:10] * 2):
            with self.subTest(password=password), self.assertRaises(PasswordPolicyError):
                password_service.validate_new_password(password)

    def test_rejects_password_based_on_email_or_service(self):
        for password in ("annabelle.devries1", "stratforge2026!!"):
            with self.subTest(password=password), self.assertRaises(PasswordPolicyError):
                password_service.validate_new_password(password, email="annabelle.devries@example.com")

    def test_no_composition_rules(self):
        password_service.validate_new_password("only lowercase words here")


class PasswordHashingTests(unittest.TestCase):
    def test_hash_is_argon2id_with_owasp_minimum(self):
        password_hash = password_service.hash_password(GOOD_PASSWORD)
        self.assertTrue(password_hash.startswith("$argon2id$"))
        self.assertIn("m=19456,t=2,p=1", password_hash)

    def test_same_password_gives_different_hashes(self):
        self.assertNotEqual(password_service.hash_password(GOOD_PASSWORD), password_service.hash_password(GOOD_PASSWORD))

    def test_verify(self):
        password_hash = password_service.hash_password(GOOD_PASSWORD)
        self.assertTrue(password_service.verify_password(password_hash, GOOD_PASSWORD))
        self.assertFalse(password_service.verify_password(password_hash, GOOD_PASSWORD + "x"))
        self.assertFalse(password_service.verify_password(None, GOOD_PASSWORD))
        self.assertFalse(password_service.verify_password("not-a-hash", GOOD_PASSWORD))


class AccessTokenTests(unittest.TestCase):
    def test_round_trip(self):
        token = token_service.create_access_token(42)
        self.assertEqual(token_service.decode_access_token(token)["sub"], "42")

    def test_expired_token_is_rejected(self):
        token = token_service.create_access_token(42, now=datetime.now(timezone.utc) - timedelta(minutes=16))
        with self.assertRaises(InvalidTokenError):
            token_service.decode_access_token(token)

    def test_token_signed_with_other_secret_is_rejected(self):
        now = datetime.now(timezone.utc)
        forged = jwt.encode(
            {"iss": "stratforge", "sub": "1", "iat": now, "exp": now + timedelta(minutes=5), "type": "access"},
            "another-secret-that-is-also-32-characters",
            algorithm="HS256",
        )
        with self.assertRaises(InvalidTokenError):
            token_service.decode_access_token(forged)

    def test_unsigned_token_is_rejected(self):
        now = datetime.now(timezone.utc)
        unsigned = jwt.encode(
            {"iss": "stratforge", "sub": "1", "iat": now, "exp": now + timedelta(minutes=5), "type": "access"},
            None,
            algorithm="none",
        )
        with self.assertRaises(InvalidTokenError):
            token_service.decode_access_token(unsigned)


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.service, self.repository, self.clock = make_service()
        self.service.register("Ann", "Ann@Example.com ", GOOD_PASSWORD)

    def test_register_normalizes_email_and_rejects_duplicates(self):
        self.assertIsNotNone(self.repository.get_user_by_email("ann@example.com"))
        with self.assertRaises(EmailTakenError):
            self.service.register("Ann 2", "ANN@example.com", GOOD_PASSWORD)

    def test_login_returns_tokens_for_the_user(self):
        result = self.service.login("ann@example.com", GOOD_PASSWORD, "10.0.0.1")
        self.assertEqual(result.user, {"id": 1, "name": "Ann", "email": "ann@example.com", "two_factor_enabled": False})
        self.assertEqual(token_service.decode_access_token(result.access_token)["sub"], "1")
        self.assertNotIn("password_hash", result.user)

    def test_wrong_password_and_unknown_email_give_the_same_error(self):
        with self.assertRaises(InvalidCredentialsError) as wrong_password:
            self.service.login("ann@example.com", "not the right password at all")
        with self.assertRaises(InvalidCredentialsError) as unknown_email:
            self.service.login("bob@example.com", GOOD_PASSWORD)
        self.assertEqual(wrong_password.exception.message, unknown_email.exception.message)

    def test_account_is_locked_after_five_failures_even_with_correct_password(self):
        for _ in range(5):
            with self.assertRaises(InvalidCredentialsError):
                self.service.login("ann@example.com", "not the right password at all", "10.0.0.1")
        with self.assertRaises(TooManyAttemptsError):
            self.service.login("ann@example.com", GOOD_PASSWORD, "10.0.0.2")

        self.clock.advance(minutes=16)
        self.service.login("ann@example.com", GOOD_PASSWORD, "10.0.0.2")

    def test_ip_is_locked_after_twenty_failures_across_accounts(self):
        for index in range(20):
            with self.assertRaises(InvalidCredentialsError):
                self.service.login(f"user{index}@example.com", GOOD_PASSWORD, "10.0.0.9")
        with self.assertRaises(TooManyAttemptsError):
            self.service.login("ann@example.com", GOOD_PASSWORD, "10.0.0.9")

    def test_ip_is_limited_to_twenty_registrations_including_failed_ones(self):
        with self.assertRaises(EmailTakenError):
            self.service.register("Ann 2", "ann@example.com", GOOD_PASSWORD, "10.0.0.7")
        for index in range(19):
            self.service.register(f"User {index}", f"user{index}@example.com", GOOD_PASSWORD, "10.0.0.7")
        with self.assertRaises(TooManyAttemptsError):
            self.service.register("Late", "late@example.com", GOOD_PASSWORD, "10.0.0.7")

        self.service.register("Other", "other@example.com", GOOD_PASSWORD, "10.0.0.8")
        self.clock.advance(minutes=16)
        self.service.register("Late", "late@example.com", GOOD_PASSWORD, "10.0.0.7")


class RefreshTokenTests(unittest.TestCase):
    def setUp(self):
        self.service, self.repository, self.clock = make_service()
        self.first = self.service.register("Ann", "ann@example.com", GOOD_PASSWORD)

    def test_refresh_rotates_the_token(self):
        self.clock.advance(minutes=10)
        second = self.service.refresh(self.first.refresh_token)
        self.assertNotEqual(second.refresh_token, self.first.refresh_token)
        self.assertEqual(second.user["id"], 1)

        self.clock.advance(minutes=10)
        self.service.refresh(second.refresh_token)

    def test_reuse_of_a_replaced_token_ends_the_whole_session(self):
        second = self.service.refresh(self.first.refresh_token)
        self.clock.advance(minutes=5)

        with self.assertRaises(InvalidTokenError):
            self.service.refresh(self.first.refresh_token)
        with self.assertRaises(InvalidTokenError):
            self.service.refresh(second.refresh_token)
        self.assertIn("refresh_reuse", [e["event"] for e in self.repository.events])

    def test_reuse_within_grace_period_keeps_the_session(self):
        second = self.service.refresh(self.first.refresh_token)
        self.clock.advance(seconds=5)

        with self.assertRaises(InvalidTokenError):
            self.service.refresh(self.first.refresh_token)
        self.service.refresh(second.refresh_token)

    def test_token_expires_after_one_hour_without_use(self):
        self.clock.advance(minutes=61)
        with self.assertRaises(InvalidTokenError):
            self.service.refresh(self.first.refresh_token)

    def test_session_ends_after_24_hours_even_when_active(self):
        start = self.clock.now
        token = self.first.refresh_token
        for _ in range(48):
            self.clock.advance(minutes=30)
            try:
                token = self.service.refresh(token).refresh_token
            except InvalidTokenError:
                break
        self.assertGreaterEqual(self.clock.now - start, timedelta(hours=24))
        self.assertLessEqual(self.clock.now - start, timedelta(hours=24, minutes=30))

    def test_logout_revokes_the_session(self):
        second = self.service.refresh(self.first.refresh_token)
        self.service.logout(second.refresh_token)
        with self.assertRaises(InvalidTokenError):
            self.service.refresh(second.refresh_token)

    def test_unknown_or_missing_token_is_rejected(self):
        for token in (None, "", "made-up-token"):
            with self.subTest(token=token), self.assertRaises(InvalidTokenError):
                self.service.refresh(token)


class CurrentUserDependencyTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()

        @app.get("/whoami")
        def whoami(user_id: int = Depends(get_current_user_id)):
            return {"user_id": user_id}

        @app.get("/setup")
        def setup(user_id: int = Depends(get_setup_user_id)):
            return {"user_id": user_id}

        self.client = TestClient(app)

    def test_missing_token_gives_401(self):
        self.assertEqual(self.client.get("/whoami").status_code, 401)

    def test_user_id_header_is_ignored(self):
        self.assertEqual(self.client.get("/whoami", headers={"user-id": "1"}).status_code, 401)

    def test_valid_token_gives_the_user(self):
        now = datetime.now(timezone.utc)
        token = token_service.create_access_token(7, now, mfa_at=now)
        response = self.client.get("/whoami", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.json(), {"user_id": 7})

    def test_session_without_2fa_only_reaches_the_setup(self):
        headers = {"Authorization": f"Bearer {token_service.create_access_token(7)}"}
        response = self.client.get("/whoami", headers=headers)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "two_factor_setup_required")
        self.assertEqual(self.client.get("/setup", headers=headers).json(), {"user_id": 7})

    def test_expired_token_gives_401(self):
        token = token_service.create_access_token(7, now=datetime.now(timezone.utc) - timedelta(hours=1))
        response = self.client.get("/whoami", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 401)


def totp_code(secret, at):
    return pyotp.TOTP(secret).at(at)


def enable_two_factor(service, clock, user_id, refresh_token):
    setup = service.start_totp_setup(user_id)
    enabled = service.enable_totp(user_id, refresh_token, totp_code(setup.secret, clock.now))
    clock.advance(seconds=30)
    return setup.secret, enabled.recovery_codes


class TwoFactorSetupTests(unittest.TestCase):
    def setUp(self):
        self.service, self.repository, self.clock = make_service()
        self.session = self.service.register("Ann", "ann@example.com", GOOD_PASSWORD)

    def test_setup_stores_only_an_encrypted_pending_secret(self):
        setup = self.service.start_totp_setup(1)
        stored = self.repository.users[1]["totp_pending_secret_encrypted"]
        self.assertNotIn(setup.secret, stored)
        self.assertTrue(setup.otpauth_uri.startswith("otpauth://totp/StratForge:ann%40example.com?"))
        self.assertIn("<svg", setup.qr_svg)
        self.assertIsNone(self.repository.users[1]["totp_enabled_at"])

    def test_enable_needs_a_valid_code_and_returns_ten_recovery_codes(self):
        setup = self.service.start_totp_setup(1)
        with self.assertRaises(InvalidCredentialsError):
            self.service.enable_totp(1, self.session.refresh_token, "000000")

        enabled = self.service.enable_totp(1, self.session.refresh_token, totp_code(setup.secret, self.clock.now))
        self.assertEqual(len(enabled.recovery_codes), 10)
        self.assertEqual(len(set(enabled.recovery_codes)), 10)
        self.assertIn("otp", token_service.decode_access_token(enabled.access_token, self.clock.now)["amr"])
        self.assertTrue(self.service.get_user(1)["two_factor_enabled"])
        self.assertEqual(self.service.get_user(1)["recovery_codes_left"], 10)
        for stored in self.repository.recovery_codes:
            self.assertTrue(stored["code_hash"].startswith("$argon2id$"))

    def test_enable_without_setup_or_twice_is_refused(self):
        with self.assertRaises(TwoFactorStateError):
            self.service.enable_totp(1, self.session.refresh_token, "123456")
        enable_two_factor(self.service, self.clock, 1, self.session.refresh_token)
        with self.assertRaises(TwoFactorStateError):
            self.service.start_totp_setup(1)


class TwoFactorLoginTests(unittest.TestCase):
    def setUp(self):
        self.service, self.repository, self.clock = make_service()
        session = self.service.register("Ann", "ann@example.com", GOOD_PASSWORD)
        self.secret, self.recovery_codes = enable_two_factor(self.service, self.clock, 1, session.refresh_token)

    def login_challenge(self):
        challenge = self.service.login("ann@example.com", GOOD_PASSWORD, "10.0.0.1")
        self.assertIsInstance(challenge, MfaChallenge)
        return challenge.mfa_token

    def test_password_alone_gives_no_session(self):
        mfa_token = self.login_challenge()
        with self.assertRaises(InvalidTokenError):
            token_service.decode_access_token(mfa_token, self.clock.now)

    def test_totp_code_completes_login(self):
        result = self.service.complete_mfa_login(self.login_challenge(), totp_code(self.secret, self.clock.now))
        self.assertIsInstance(result, AuthResult)
        claims = token_service.decode_access_token(result.access_token, self.clock.now)
        self.assertEqual(claims["amr"], ["pwd", "otp"])
        self.assertIn("mfa_at", claims)

    def test_a_code_cannot_be_used_twice(self):
        code = totp_code(self.secret, self.clock.now)
        self.service.complete_mfa_login(self.login_challenge(), code)
        with self.assertRaises(InvalidCredentialsError):
            self.service.complete_mfa_login(self.login_challenge(), code)

    def test_previous_step_is_accepted_but_older_is_not(self):
        self.clock.advance(minutes=2)
        previous = totp_code(self.secret, self.clock.now - timedelta(seconds=30))
        older = totp_code(self.secret, self.clock.now - timedelta(seconds=90))
        with self.assertRaises(InvalidCredentialsError):
            self.service.complete_mfa_login(self.login_challenge(), older)
        self.service.complete_mfa_login(self.login_challenge(), previous)

    def test_recovery_code_works_once(self):
        code = self.recovery_codes[0].upper().replace("-", " ")
        self.service.complete_mfa_login(self.login_challenge(), code)
        self.assertEqual(self.service.get_user(1)["recovery_codes_left"], 9)
        with self.assertRaises(InvalidCredentialsError):
            self.service.complete_mfa_login(self.login_challenge(), code)

    def test_five_wrong_codes_lock_the_second_step(self):
        for _ in range(5):
            with self.assertRaises(InvalidCredentialsError):
                self.service.complete_mfa_login(self.login_challenge(), "000000")
        with self.assertRaises(TooManyAttemptsError):
            self.service.complete_mfa_login(self.login_challenge(), totp_code(self.secret, self.clock.now))

    def test_expired_mfa_token_is_rejected(self):
        old = token_service.create_mfa_token(1, now=datetime.now(timezone.utc) - timedelta(minutes=6))
        with self.assertRaises(InvalidTokenError):
            self.service.complete_mfa_login(old, totp_code(self.secret, self.clock.now))

    def test_refresh_keeps_the_2fa_moment(self):
        result = self.service.complete_mfa_login(self.login_challenge(), totp_code(self.secret, self.clock.now))
        mfa_at = token_service.decode_access_token(result.access_token, self.clock.now)["mfa_at"]
        self.clock.advance(minutes=20)
        refreshed = self.service.refresh(result.refresh_token)
        self.assertEqual(token_service.decode_access_token(refreshed.access_token, self.clock.now)["mfa_at"], mfa_at)


class StepUpAndAccountTests(unittest.TestCase):
    def setUp(self):
        self.service, self.repository, self.clock = make_service()
        self.session = self.service.register("Ann", "ann@example.com", GOOD_PASSWORD)

    def test_reauth_needs_two_factor(self):
        with self.assertRaises(TwoFactorStateError):
            self.service.reauthenticate(1, self.session.refresh_token, "123456")

    def test_reauth_refreshes_mfa_at_for_the_session(self):
        secret, _ = enable_two_factor(self.service, self.clock, 1, self.session.refresh_token)
        self.clock.advance(minutes=30)
        result = self.service.reauthenticate(1, self.session.refresh_token, totp_code(secret, self.clock.now))
        self.assertEqual(token_service.decode_access_token(result.access_token, self.clock.now)["mfa_at"], int(self.clock.now.timestamp()))
        self.assertIsNone(result.refresh_token)

    def test_change_password_logs_out_other_devices_only(self):
        other = self.service.login("ann@example.com", GOOD_PASSWORD)
        new_password = "slow and steady wins the backtest"
        self.service.change_password(1, self.session.refresh_token, GOOD_PASSWORD, new_password)

        with self.assertRaises(InvalidTokenError):
            self.service.refresh(other.refresh_token)
        self.service.refresh(self.session.refresh_token)
        self.service.login("ann@example.com", new_password)

    def test_change_password_checks_current_password_and_policy(self):
        with self.assertRaises(InvalidCredentialsError):
            self.service.change_password(1, self.session.refresh_token, "not my password at all", "slow and steady wins the backtest")
        with self.assertRaises(PasswordPolicyError):
            self.service.change_password(1, self.session.refresh_token, GOOD_PASSWORD, "short!")
        with self.assertRaises(PasswordPolicyError):
            self.service.change_password(1, self.session.refresh_token, GOOD_PASSWORD, GOOD_PASSWORD)

    def test_change_password_needs_a_code_when_two_factor_is_on(self):
        secret, _ = enable_two_factor(self.service, self.clock, 1, self.session.refresh_token)
        new_password = "slow and steady wins the backtest"
        with self.assertRaises(InvalidCredentialsError):
            self.service.change_password(1, self.session.refresh_token, GOOD_PASSWORD, new_password)
        self.service.change_password(1, self.session.refresh_token, GOOD_PASSWORD, new_password, totp_code(secret, self.clock.now))

    def test_regenerated_recovery_codes_replace_the_old_ones(self):
        secret, old_codes = enable_two_factor(self.service, self.clock, 1, self.session.refresh_token)
        new_codes = self.service.regenerate_recovery_codes(1, totp_code(secret, self.clock.now))
        self.assertEqual(len(new_codes), 10)
        self.assertTrue(set(new_codes).isdisjoint(old_codes))

        challenge = self.service.login("ann@example.com", GOOD_PASSWORD)
        with self.assertRaises(InvalidCredentialsError):
            self.service.complete_mfa_login(challenge.mfa_token, old_codes[0])
        self.service.complete_mfa_login(challenge.mfa_token, new_codes[0])


class StepUpDependencyTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()

        @app.post("/sensitive")
        def sensitive(user_id: int = Depends(require_recent_mfa)):
            return {"user_id": user_id}

        self.client = TestClient(app)

    def call(self, token):
        return self.client.post("/sensitive", headers={"Authorization": f"Bearer {token}"})

    def test_token_without_2fa_is_refused(self):
        response = self.call(token_service.create_access_token(3))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "step_up_required")

    def test_recent_2fa_is_accepted_and_old_2fa_is_refused(self):
        now = datetime.now(timezone.utc)
        self.assertEqual(self.call(token_service.create_access_token(3, now, mfa_at=now - timedelta(minutes=5))).status_code, 200)
        self.assertEqual(self.call(token_service.create_access_token(3, now, mfa_at=now - timedelta(minutes=11))).status_code, 403)

    def test_mfa_token_is_not_an_access_token(self):
        self.assertEqual(self.call(token_service.create_mfa_token(3)).status_code, 401)


class FakeStrategy:
    def __init__(self, strategy_id, user_id):
        self.id = strategy_id
        self.user_id = user_id
        self.principle = "rule_based"
        self.parameters = {}

    def to_dict(self):
        return {"id": self.id, "user_id": self.user_id}


class FakeStrategyRepository:
    def __init__(self):
        self.deleted = []

    def get_strategy_by_id(self, strategy_id):
        return FakeStrategy(strategy_id, user_id=1)

    def delete_strategy(self, strategy_id):
        self.deleted.append(strategy_id)
        return {"id": strategy_id}


class StrategyOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.service = StrategyService()
        self.service.repository = FakeStrategyRepository()

    def test_owner_can_read_and_delete(self):
        self.assertEqual(self.service.get_strategy(3, user_id=1)["id"], 3)
        self.service.delete_strategy(3, user_id=1)
        self.assertEqual(self.service.repository.deleted, [3])

    def test_other_user_gets_not_found(self):
        with self.assertRaises(ValueError):
            self.service.get_strategy(3, user_id=2)
        with self.assertRaises(ValueError):
            self.service.delete_strategy(3, user_id=2)
        self.assertEqual(self.service.repository.deleted, [])


if __name__ == "__main__":
    unittest.main()
