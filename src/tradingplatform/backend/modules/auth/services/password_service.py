from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from modules.auth.config import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from modules.auth.errors import PasswordPolicyError

# Argon2id with the OWASP minimum: 19 MiB memory, 2 iterations, parallelism 1.
# argon2-cffi generates a random salt per hash and stores it, together with
# these parameters, inside the hash string.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)

BLOCKLIST_FILE = Path(__file__).resolve().parents[1] / "data" / "common_passwords.txt"

# Words tied to this service, which NIST lists as context-specific to block.
CONTEXT_WORDS = ("stratforge", "strat forge")

KEYBOARD_ROWS = (
    "0123456789",
    "abcdefghijklmnopqrstuvwxyz",
    "qwertyuiop",
    "asdfghjkl",
    "zxcvbnm",
)


@lru_cache(maxsize=1)
def _blocklist() -> frozenset[str]:
    lines = BLOCKLIST_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line.strip())


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    # With no account the password is checked against a dummy hash, so a
    # missing account takes as long as a wrong password.
    try:
        matches = _hasher.verify(password_hash or _dummy_hash(), password)
    except (VerificationError, InvalidHashError):
        return False

    return matches and password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash("stratforge-dummy-password-for-timing")


def _is_sequence(value: str) -> bool:
    for row in KEYBOARD_ROWS:
        if value in row or value in row[::-1]:
            return True
    return False


def _is_repetition(value: str) -> bool:
    # True for a short block repeated, such as "9876543210" twice.
    for size in range(1, len(value) // 2 + 1):
        if len(value) % size == 0 and value == value[:size] * (len(value) // size):
            return True
    return False


def validate_new_password(password: str, email: str | None = None, name: str | None = None) -> None:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise PasswordPolicyError(
            f"Use at least {PASSWORD_MIN_LENGTH} characters. A longer passphrase is stronger and easier to remember than a complex word."
        )

    if len(password) > PASSWORD_MAX_LENGTH:
        raise PasswordPolicyError(f"Use at most {PASSWORD_MAX_LENGTH} characters.")

    lowered = password.lower()

    if len(set(lowered)) < 5 or _is_sequence(lowered) or _is_repetition(lowered):
        raise PasswordPolicyError("This password is too predictable. Avoid repeated characters and sequences.")

    if lowered in _blocklist():
        raise PasswordPolicyError("This password appears on a list of commonly used passwords. Choose another one.")

    personal = list(CONTEXT_WORDS)

    if email and "@" in email:
        personal.append(email.split("@", 1)[0].lower())

    if name:
        personal.append(name.strip().lower())

    for word in personal:
        if len(word) >= 4 and word in lowered and len(lowered.replace(word, "")) < PASSWORD_MIN_LENGTH:
            raise PasswordPolicyError("Do not base your password on your name, email address or 'StratForge'.")
