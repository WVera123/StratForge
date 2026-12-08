from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status

from api.dependencies.auth import get_current_user_id, get_setup_user_id
from modules.auth.config import (
    ACCESS_TOKEN_MINUTES,
    REFRESH_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    REFRESH_TOKEN_MAX_HOURS,
    cookie_secure,
)
from modules.auth.errors import AuthError
from modules.auth.schemas.auth import (
    ChangePasswordRequest,
    CodeRequest,
    LoginRequest,
    LoginResponse,
    MfaLoginRequest,
    RecoveryCodesResponse,
    RegisterRequest,
    TokenResponse,
    TotpEnabledResponse,
    TotpSetupResponse,
    UserOut,
)
from modules.auth.services.auth_service import AuthResult, AuthService, MfaChallenge

router = APIRouter(prefix="/auth", tags=["Authentication"])
auth_service = AuthService()

RefreshCookie = Cookie(default=None, alias=REFRESH_COOKIE_NAME)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _raise(error: AuthError):
    raise HTTPException(status_code=error.status_code, detail=error.message) from error


def _set_refresh_cookie(response: Response, token: str) -> None:
    # httpOnly: not readable by JavaScript. SameSite=Strict: not sent by other
    # sites. Path=/auth: only sent to the auth endpoints.
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=REFRESH_TOKEN_MAX_HOURS * 3600,
        httponly=True,
        secure=cookie_secure(),
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=cookie_secure(),
        samesite="strict",
    )


def _token_response(response: Response, result: AuthResult) -> TokenResponse:
    if result.refresh_token:
        _set_refresh_cookie(response, result.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(
        access_token=result.access_token,
        expires_in=ACCESS_TOKEN_MINUTES * 60,
        user=UserOut(**result.user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, response: Response):
    try:
        result = auth_service.register(body.name, body.email, body.password, _client_ip(request))
    except AuthError as error:
        _raise(error)
    return _token_response(response, result)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, response: Response):
    try:
        result = auth_service.login(body.email, body.password, _client_ip(request))
    except AuthError as error:
        _raise(error)

    if isinstance(result, MfaChallenge):
        response.headers["Cache-Control"] = "no-store"
        return LoginResponse(mfa_required=True, mfa_token=result.mfa_token)

    return LoginResponse(**_token_response(response, result).model_dump())


@router.post("/login/2fa", response_model=TokenResponse)
def login_second_factor(body: MfaLoginRequest, request: Request, response: Response):
    try:
        result = auth_service.complete_mfa_login(body.mfa_token, body.code, _client_ip(request))
    except AuthError as error:
        _raise(error)
    return _token_response(response, result)


@router.post("/refresh", response_model=TokenResponse)
def refresh(response: Response, refresh_token: str | None = RefreshCookie):
    try:
        result = auth_service.refresh(refresh_token)
    except AuthError as error:
        # The cookie is left alone: on a race between two tabs the other tab
        # has already stored a newer token under the same name.
        _raise(error)
    return _token_response(response, result)


@router.post("/reauth", response_model=TokenResponse)
def reauthenticate(
    body: CodeRequest,
    request: Request,
    response: Response,
    user_id: int = Depends(get_current_user_id),
    refresh_token: str | None = RefreshCookie,
):
    try:
        result = auth_service.reauthenticate(user_id, refresh_token, body.code, _client_ip(request))
    except AuthError as error:
        _raise(error)
    return _token_response(response, result)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, refresh_token: str | None = RefreshCookie):
    auth_service.logout(refresh_token)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user_id: int = Depends(get_setup_user_id)):
    try:
        return auth_service.get_user(user_id)
    except AuthError as error:
        _raise(error)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    response: Response,
    user_id: int = Depends(get_current_user_id),
    refresh_token: str | None = RefreshCookie,
):
    try:
        auth_service.change_password(
            user_id, refresh_token, body.current_password, body.new_password, body.code, _client_ip(request)
        )
    except AuthError as error:
        _raise(error)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/2fa/setup", response_model=TotpSetupResponse)
def start_two_factor_setup(response: Response, user_id: int = Depends(get_setup_user_id)):
    try:
        setup = auth_service.start_totp_setup(user_id)
    except AuthError as error:
        _raise(error)
    response.headers["Cache-Control"] = "no-store"
    return TotpSetupResponse(secret=setup.secret, otpauth_uri=setup.otpauth_uri, qr_svg=setup.qr_svg)


@router.post("/2fa/enable", response_model=TotpEnabledResponse)
def enable_two_factor(
    body: CodeRequest,
    request: Request,
    response: Response,
    user_id: int = Depends(get_setup_user_id),
    refresh_token: str | None = RefreshCookie,
):
    try:
        result = auth_service.enable_totp(user_id, refresh_token, body.code, _client_ip(request))
    except AuthError as error:
        _raise(error)
    response.headers["Cache-Control"] = "no-store"
    return TotpEnabledResponse(
        access_token=result.access_token,
        expires_in=ACCESS_TOKEN_MINUTES * 60,
        recovery_codes=result.recovery_codes,
    )


@router.post("/2fa/recovery-codes", response_model=RecoveryCodesResponse)
def regenerate_recovery_codes(
    body: CodeRequest,
    request: Request,
    response: Response,
    user_id: int = Depends(get_current_user_id),
):
    try:
        codes = auth_service.regenerate_recovery_codes(user_id, body.code, _client_ip(request))
    except AuthError as error:
        _raise(error)
    response.headers["Cache-Control"] = "no-store"
    return RecoveryCodesResponse(recovery_codes=codes)
