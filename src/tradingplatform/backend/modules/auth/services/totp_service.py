import hmac
import io
import secrets
from datetime import datetime

import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken

from modules.auth.config import RECOVERY_CODE_COUNT, TOTP_ISSUER, totp_encryption_key
from modules.auth.services import password_service

# Recovery codes avoid characters that are easy to mix up (0/o, 1/l/i).
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def encrypt_secret(secret: str) -> str:
    # The TOTP secret must be readable again to check codes, so it is
    # encrypted (Fernet: AES-128-CBC + HMAC) instead of hashed (OWASP MFA).
    return Fernet(totp_encryption_key().encode()).encrypt(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    try:
        return Fernet(totp_encryption_key().encode()).decrypt(encrypted.encode()).decode()
    except InvalidToken as error:
        raise RuntimeError("The stored 2FA secret cannot be decrypted. Was TOTP_ENCRYPTION_KEY changed?") from error


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=TOTP_ISSUER)


def qr_svg(uri: str) -> str:
    buffer = io.BytesIO()
    segno.make(uri, error="m").save(buffer, kind="svg", scale=5, border=2, xmldecl=False, svgns=True)
    return buffer.getvalue().decode()


def normalize_code(code: str) -> str:
    return "".join(character for character in code.lower() if character.isalnum())


def verify_totp(secret: str, code: str, now: datetime, last_used_step: int | None) -> int | None:
    # Accepts the current 30-second step and the one before it, and never a
    # step that was already used (OWASP: single use, small window). Returns
    # the accepted step so the caller can store it.
    code = normalize_code(code)

    if len(code) != 6 or not code.isdigit():
        return None

    totp = pyotp.TOTP(secret)
    current_step = totp.timecode(now)

    for step in (current_step, current_step - 1):
        if last_used_step is not None and step <= last_used_step:
            continue

        expected = totp.generate_otp(step)

        if hmac.compare_digest(expected, code):
            return step

    return None


def new_recovery_codes() -> list[str]:
    codes = []

    for _ in range(RECOVERY_CODE_COUNT):
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(10))
        codes.append(f"{raw[:5]}-{raw[5:]}")

    return codes


def hash_recovery_code(code: str) -> str:
    return password_service.hash_password(normalize_code(code))


def is_recovery_code_format(code: str) -> bool:
    normalized = normalize_code(code)
    return len(normalized) == 10 and all(character in RECOVERY_ALPHABET for character in normalized)
