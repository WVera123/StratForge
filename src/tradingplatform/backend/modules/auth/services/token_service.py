import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from modules.auth.config import (
    ACCESS_TOKEN_MINUTES,
    JWT_ALGORITHM,
    JWT_ISSUER,
    MFA_TOKEN_MINUTES,
    jwt_secret,
)
from modules.auth.errors import InvalidTokenError

CLOCK_SKEW_SECONDS = 60


def _encode(claims: dict) -> str:
    return jwt.encode(claims, jwt_secret(), algorithm=JWT_ALGORITHM)


def create_access_token(user_id: int, now: datetime | None = None, mfa_at: datetime | None = None) -> str:
    issued_at = now or datetime.now(timezone.utc)
    claims = {
        "iss": JWT_ISSUER,
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=ACCESS_TOKEN_MINUTES),
        "jti": uuid.uuid4().hex,
        "type": "access",
        "amr": ["pwd", "otp"] if mfa_at else ["pwd"],
    }

    # Moment of the last 2FA check in this login session, for step-up.
    if mfa_at:
        claims["mfa_at"] = int(mfa_at.timestamp())

    return _encode(claims)


def create_mfa_token(user_id: int, now: datetime | None = None) -> str:
    # Proof that the password was correct. Only accepted by /auth/login/2fa, never as an access token.
    issued_at = now or datetime.now(timezone.utc)
    return _encode({
        "iss": JWT_ISSUER,
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=MFA_TOKEN_MINUTES),
        "jti": uuid.uuid4().hex,
        "type": "mfa",
    })


def _decode(token: str, expected_type: str, expired_message: str, now: datetime | None) -> dict:
    # PyJWT checks signature, algorithm and issuer, and that every claim used
    # below is present. Expiry is checked here against the given clock, so the
    # service's clock is used (the real time in production).
    try:
        claims = jwt.decode(
            token,
            jwt_secret(),
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss"], "verify_exp": False, "verify_iat": False},
        )
    except jwt.PyJWTError as error:
        raise InvalidTokenError("Invalid token.") from error

    current = (now or datetime.now(timezone.utc)).timestamp()

    if not isinstance(claims["exp"], int) or not isinstance(claims["iat"], int):
        raise InvalidTokenError("Invalid token.")

    if claims["exp"] <= current:
        raise InvalidTokenError(expired_message)

    if claims["iat"] > current + CLOCK_SKEW_SECONDS:
        raise InvalidTokenError("Invalid token.")

    if claims.get("type") != expected_type or not str(claims["sub"]).isdigit():
        raise InvalidTokenError("Invalid token.")

    return claims


def decode_access_token(token: str, now: datetime | None = None) -> dict:
    return _decode(token, "access", "Your session has expired.", now)


def decode_mfa_token(token: str, now: datetime | None = None) -> dict:
    return _decode(token, "mfa", "The login step has expired. Please enter your password again.", now)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    # The token is 256 random bits, not a password, so a fast hash is enough:
    # it only keeps a database leak from handing out usable tokens.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
