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

# Upper limits of the system for the PoC (research document 6.5.2). A user
# can choose lower limits per session, never higher ones.
MAX_SESSION_AMOUNT = 250.0
MAX_USER_AMOUNT = 500.0
MAX_ORDER_AMOUNT = 100.0
MAX_ORDERS_PER_HOUR = 30
MAX_ORDERS_PER_DAY = 200
MAX_DAILY_LOSS_PCT = 10.0
MAX_SESSION_LOSS_PCT = 25.0
MAX_PRICE_DEVIATION_PCT = 2.0
MAX_SPREAD_PCT = 0.5

# Defaults of the session limits (6.5.2).
DEFAULT_DAILY_LOSS_PCT = 5.0
DEFAULT_SESSION_LOSS_PCT = 15.0
# Orders per hour/day: this many times the highest number in Paper Trading.
ORDER_RATE_FACTOR = 3

# A session pauses when market data is missing for this long (6.5.3).
MARKET_DATA_PAUSE_SECONDS = 300

# Advised minimum of completed paper trades before going live (RISK-15).
MIN_PAPER_ROUND_TRIPS = 30

# Worker heartbeat (6.5.5): written every 10 s; the API reports an outage
# after 60 s, within one candle of the shortest timeframe (RISK-11).
WORKER_NAME = "at_poc_worker"
HEARTBEAT_SECONDS = 10
HEARTBEAT_TIMEOUT_SECONDS = 60

KRAKEN_WS_AUTH_URL = os.environ.get("KRAKEN_WS_AUTH_URL", "wss://ws-auth.kraken.com/v2")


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
