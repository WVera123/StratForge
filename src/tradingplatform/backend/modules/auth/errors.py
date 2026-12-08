class AuthError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class InvalidCredentialsError(AuthError):
    status_code = 401


class InvalidTokenError(AuthError):
    status_code = 401


class TooManyAttemptsError(AuthError):
    status_code = 429


class EmailTakenError(AuthError):
    status_code = 409


class PasswordPolicyError(AuthError):
    status_code = 400


class StepUpRequiredError(AuthError):
    status_code = 403


class TwoFactorStateError(AuthError):
    status_code = 409


class IncorrectSecretError(InvalidCredentialsError):
    # Wrong password or code inside a logged-in session. 400 instead of 401,
    # so the frontend does not mistake it for an expired access token and
    # repeat the request (which would count twice towards the lockout).
    status_code = 400
