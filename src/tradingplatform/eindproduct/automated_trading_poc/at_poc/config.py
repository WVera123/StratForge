import os
from pathlib import Path

from dotenv import load_dotenv

from at_poc import BACKEND_DIR

# Same .env as the backend (DATABASE_URL, JWT_SECRET), so a login on the
# StratForge backend is also valid here.
load_dotenv(BACKEND_DIR / ".env")

KRAKEN_API_URL = os.environ.get("KRAKEN_API_URL", "https://api.kraken.com")

# HTTP timeout per request. A timeout on AddOrder means "unknown", never
# "not placed" (research document 6.4.3).
REQUEST_TIMEOUT_SECONDS = 10

# Queries are retried on temporary errors with exponential backoff (6.5.3).
# AddOrder is never retried automatically.
QUERY_RETRIES = 3
RETRY_BASE_SECONDS = 1.0

# The API waits this long for the worker to finish a job.
JOB_WAIT_SECONDS = 20
WORKER_POLL_SECONDS = 1.0


def live_trading_enabled() -> bool:
    # Platform-wide switch (RISK-22). Off by default: in phase 3 orders are
    # only validated, never placed.
    return os.environ.get("LIVE_TRADING_ENABLED", "false").strip().lower() == "true"


def _read_pem(variable: str) -> bytes:
    path = os.environ.get(variable, "")

    if not path:
        raise RuntimeError(
            f"{variable} is missing. Run `python -m at_poc.cli generate-keys` and add the path "
            "to src/tradingplatform/backend/.env."
        )

    return Path(path).read_bytes()


def credential_public_key() -> bytes:
    # The API only has the public key: it can encrypt a Kraken key, never
    # decrypt it (6.3.6).
    return _read_pem("KRAKEN_KEY_PUBLIC_KEY_FILE")


def credential_private_key() -> bytes:
    # Only the worker sets this variable (ATN-02, ATN-05).
    return _read_pem("KRAKEN_KEY_PRIVATE_KEY_FILE")
