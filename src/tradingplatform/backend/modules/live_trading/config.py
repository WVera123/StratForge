import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]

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

# Defaults of the session limits (research document 6.5.2). The user chooses
# the limits per session. Unlike the Proof of Concept there are no upper
# limits of the system: the user trades with their own money on their own
# account, so only Kraken's minimum order sizes apply.
DEFAULT_DAILY_LOSS_PCT = 5.0
DEFAULT_SESSION_LOSS_PCT = 15.0
DEFAULT_PRICE_DEVIATION_PCT = 2.0
DEFAULT_SPREAD_PCT = 0.5
# Orders per hour/day: this many times the highest number in Paper Trading,
# or these numbers when the strategy has no paper orders yet.
ORDER_RATE_FACTOR = 3
DEFAULT_ORDERS_PER_HOUR = 30
DEFAULT_ORDERS_PER_DAY = 200

# A session pauses when market data is missing for this long (6.5.3).
MARKET_DATA_PAUSE_SECONDS = 300

# A short goes through Kraken spot margin (research document 6.2.2). 2 is the
# lowest leverage Kraken accepts; the position itself is never larger than
# the session amount, so the exposure stays 1x, as for a long position.
MARGIN_LEVERAGE = 2
# Kraken's margin call and liquidation levels for BTC, ETH and SOL, as
# margin level = equity / initial margin x 100 (AssetPairs, 11 December 2026).
MARGIN_CALL_LEVEL_PCT = 80
LIQUIDATION_LEVEL_PCT = 40


def price_rise_to_level(level_pct: float, leverage: int = MARGIN_LEVERAGE) -> float:
    # Price rise in % at which a short of 1x the session amount reaches the
    # margin level: the level starts at leverage x 100% and falls with the
    # loss (6.2.2).
    return round((1 - level_pct / (leverage * 100)) * 100, 1)

# Advised minimum of completed paper trades before going live (RISK-15).
MIN_PAPER_ROUND_TRIPS = 30

# Worker heartbeat (6.5.5): written every 10 s; the API reports an outage
# after 60 s, within one candle of the shortest timeframe (RISK-11).
WORKER_NAME = "live_trading_worker"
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
            f"{variable} is missing. Run `python -m modules.live_trading.cli generate-keys` and add the path "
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
