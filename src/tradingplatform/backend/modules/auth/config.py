import os
from pathlib import Path

from dotenv import load_dotenv

# Same .env file as database.py (backend/.env).
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Token lifetimes, see research document 6.3.4 and AUTH-07.
ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_IDLE_MINUTES = 60
REFRESH_TOKEN_MAX_HOURS = 24

# A replaced refresh token that comes back within this window is treated as a
# race between two tabs, not as theft: the request fails, the session survives.
REFRESH_REUSE_GRACE_SECONDS = 30

# Brute-force protection, see AUTH-10.
LOGIN_WINDOW_MINUTES = 15
MAX_FAILED_LOGINS_PER_ACCOUNT = 5
MAX_FAILED_LOGINS_PER_IP = 20
# Registrations (successful or not) per IP address in the same window, see
# Security Test finding 3 (6.3.7).
MAX_REGISTRATIONS_PER_IP = 20

# Password rules, see AUTH-02. 2FA is mandatory, so the password is never the
# only factor: NIST SP 800-63B-4 and OWASP ASVS 5.0 (V6.2.1) then allow a
# minimum of 8 characters instead of 15.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

# Two-factor authentication (mandatory for every account), see AUTH-04..06.
MFA_TOKEN_MINUTES = 5
STEP_UP_MINUTES = 10
MAX_FAILED_MFA_PER_ACCOUNT = 5
RECOVERY_CODE_COUNT = 10
TOTP_ISSUER = "StratForge"

REFRESH_COOKIE_NAME = "sf_refresh"
REFRESH_COOKIE_PATH = "/auth"

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "stratforge"


def jwt_secret() -> str:
    secret = os.environ.get("JWT_SECRET", "")

    if len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET is missing or shorter than 32 characters. "
            "Add it to src/tradingplatform/backend/.env."
        )

    return secret


def totp_encryption_key() -> str:
    key = os.environ.get("TOTP_ENCRYPTION_KEY", "")

    if not key:
        raise RuntimeError(
            "TOTP_ENCRYPTION_KEY is missing. Add a Fernet key to src/tradingplatform/backend/.env."
        )

    return key


def cookie_secure() -> bool:
    # Browsers accept Secure cookies on http://localhost, so this stays on in
    # development as well. Set COOKIE_SECURE=false only for a browser that refuses.
    return os.environ.get("COOKIE_SECURE", "true").strip().lower() != "false"
