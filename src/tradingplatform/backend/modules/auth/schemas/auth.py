from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(max_length=1024)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=1024)


class MfaLoginRequest(BaseModel):
    mfa_token: str = Field(max_length=2048)
    code: str = Field(min_length=1, max_length=32)


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=32)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=1024)
    new_password: str = Field(max_length=1024)
    code: str | None = Field(default=None, max_length=32)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    two_factor_enabled: bool = False
    recovery_codes_left: int | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class LoginResponse(BaseModel):
    # Either an mfa_token for the second step or, for an account that has not
    # set up 2FA yet, a session that can only reach the 2FA setup.
    mfa_required: bool = False
    mfa_token: str | None = None
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    user: UserOut | None = None


class TotpSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class TotpEnabledResponse(BaseModel):
    access_token: str
    expires_in: int
    recovery_codes: list[str]


class RecoveryCodesResponse(BaseModel):
    recovery_codes: list[str]
