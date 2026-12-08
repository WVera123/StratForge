import time

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from modules.auth.config import STEP_UP_MINUTES
from modules.auth.errors import InvalidTokenError
from modules.auth.services.token_service import decode_access_token

# auto_error=False so a missing header gives 401 (not 403) with our own message.
bearer_scheme = HTTPBearer(auto_error=False)

STEP_UP_REQUIRED = "step_up_required"
TWO_FACTOR_SETUP_REQUIRED = "two_factor_setup_required"


def get_access_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    # The user is taken only from a verified access token.
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not logged in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return decode_access_token(credentials.credentials)
    except InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error.message,
            headers={"WWW-Authenticate": "Bearer"},
        ) from error


def get_setup_user_id(claims: dict = Depends(get_access_claims)) -> int:
    # Also accepts a session that has not passed 2FA yet. Only for the
    # endpoints needed to set up 2FA (AUTH-04: 2FA is mandatory).
    return int(claims["sub"])


def get_current_user_id(claims: dict = Depends(get_access_claims)) -> int:
    # 2FA is mandatory: a session without a passed 2FA check (an account that
    # has not set it up yet) can reach nothing but the 2FA setup.
    if not isinstance(claims.get("mfa_at"), int):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=TWO_FACTOR_SETUP_REQUIRED)

    return int(claims["sub"])


def require_recent_mfa(claims: dict = Depends(get_access_claims)) -> int:
    # For actions with real money: the token must show a 2FA
    # check in the last STEP_UP_MINUTES. Otherwise the frontend asks for a
    # code, calls /auth/reauth and repeats the request.
    mfa_at = claims.get("mfa_at")

    if not isinstance(mfa_at, int) or time.time() - mfa_at > STEP_UP_MINUTES * 60:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=STEP_UP_REQUIRED)

    return int(claims["sub"])
