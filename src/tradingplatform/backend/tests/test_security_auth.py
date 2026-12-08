# Security Test of the authentication (research document 6.3.7): attacks and
# configuration checks through the real API routes, with the database
# replaced by the in-memory repository from test_auth.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import base64
import json
import os
import sys
import types
import unittest

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

os.environ.setdefault("JWT_SECRET", "test-secret-that-is-at-least-32-characters-long")
os.environ.setdefault("TOTP_ENCRYPTION_KEY", "dGVzdC1rZXktZm9yLXRvdHAtdGVzdHMtb25seS0zMmI=")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from api.routers import AuthRouter  # noqa: E402
from modules.auth.services import token_service  # noqa: E402
from test_auth import FakeAuthRepository, totp_code  # noqa: E402

PASSWORD = "paper hands make slow gains"
ALLOWED_ORIGIN = "http://localhost:5173"


def b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


class AuthSecurityTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeAuthRepository()
        self.original = AuthRouter.auth_service.repository
        AuthRouter.auth_service.repository = self.repository
        # https, so the client sends the Secure refresh cookie back like a browser would.
        self.client = TestClient(main.app, base_url="https://testserver")

    def tearDown(self):
        AuthRouter.auth_service.repository = self.original

    def register(self, email="ann@example.com"):
        response = self.client.post("/auth/register", json={"name": "Ann", "email": email, "password": PASSWORD})
        self.assertEqual(response.status_code, 201, response.text)
        return response

    def bearer(self, token):
        return {"Authorization": f"Bearer {token}"}

    def test_refresh_cookie_is_httponly_secure_samesite_strict_and_scoped(self):
        cookie = self.register().headers["set-cookie"].lower()
        for flag in ("httponly", "secure", "samesite=strict", "path=/auth"):
            with self.subTest(flag=flag):
                self.assertIn(flag, cookie)

    def test_token_responses_are_not_cached(self):
        self.assertEqual(self.register().headers.get("cache-control"), "no-store")

    def test_access_token_is_not_in_a_cookie(self):
        response = self.register()
        self.assertNotIn(response.json()["access_token"], response.headers["set-cookie"])

    def test_unknown_email_and_wrong_password_look_the_same(self):
        self.register()
        wrong_password = self.client.post("/auth/login", json={"email": "ann@example.com", "password": "not the password"})
        unknown_email = self.client.post("/auth/login", json={"email": "nobody@example.com", "password": "not the password"})
        self.assertEqual(wrong_password.status_code, unknown_email.status_code)
        self.assertEqual(wrong_password.json(), unknown_email.json())

    def test_sixth_login_attempt_is_blocked(self):
        self.register()
        for _ in range(5):
            self.client.post("/auth/login", json={"email": "ann@example.com", "password": "not the password"})
        response = self.client.post("/auth/login", json={"email": "ann@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)

    def test_alg_none_token_is_rejected(self):
        token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': '1', 'type': 'access', 'mfa_at': 9999999999})}."
        self.assertEqual(self.client.get("/auth/me", headers=self.bearer(token)).status_code, 401)

    def test_changed_payload_breaks_the_signature(self):
        token = self.register().json()["access_token"]
        header, _, signature = token.split(".")
        forged = f"{header}.{b64({'iss': 'stratforge', 'sub': '2', 'type': 'access', 'iat': 1, 'exp': 9999999999})}.{signature}"
        self.assertEqual(self.client.get("/auth/me", headers=self.bearer(forged)).status_code, 401)

    def test_session_without_2fa_cannot_reach_data(self):
        token = self.register().json()["access_token"]
        for method, path in (("get", "/strategies/get"), ("get", "/settings"), ("get", "/paper-trading/sessions/get")):
            with self.subTest(path=path):
                response = getattr(self.client, method)(path, headers=self.bearer(token))
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["detail"], "two_factor_setup_required")

    def test_after_2fa_setup_the_session_is_full_and_survives_refresh(self):
        token = self.register().json()["access_token"]
        setup = self.client.post("/auth/2fa/setup", headers=self.bearer(token)).json()
        enabled = self.client.post("/auth/2fa/enable", json={"code": totp_code(setup["secret"], _now())}, headers=self.bearer(token))
        self.assertEqual(enabled.status_code, 200, enabled.text)
        refreshed = self.client.post("/auth/refresh")
        self.assertEqual(refreshed.status_code, 200, refreshed.text)
        claims = token_service.decode_access_token(refreshed.json()["access_token"])
        self.assertIn("otp", claims["amr"])
        self.assertIn("mfa_at", claims)

    def test_disabling_2fa_is_not_possible(self):
        token = self.register().json()["access_token"]
        response = self.client.post("/auth/2fa/disable", json={"password": PASSWORD, "code": "000000"}, headers=self.bearer(token))
        self.assertIn(response.status_code, (404, 405))

    def test_logout_revokes_the_refresh_token(self):
        self.register()
        old_cookie = self.client.cookies.get("sf_refresh")
        self.assertEqual(self.client.post("/auth/logout").status_code, 204)
        self.client.cookies.set("sf_refresh", old_cookie, domain="testserver", path="/auth")
        self.assertEqual(self.client.post("/auth/refresh").status_code, 401)

    def test_cors_only_allows_the_own_frontend(self):
        def preflight(origin):
            return self.client.options("/auth/login", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            })

        self.assertEqual(preflight(ALLOWED_ORIGIN).headers.get("access-control-allow-origin"), ALLOWED_ORIGIN)
        self.assertIsNone(preflight("https://evil.example").headers.get("access-control-allow-origin"))


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


if __name__ == "__main__":
    unittest.main()
