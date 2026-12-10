import logging
import os
import signal
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from at_poc import config
from at_poc.credentials.crypto import decrypt_credentials
from at_poc.kraken.client import KrakenRestClient
from at_poc.kraken.errors import KrakenError, KrakenTransportError
from at_poc.kraken.pairs import PairCatalog
from at_poc.kraken.signing import NonceCounter
from at_poc import operations

logger = logging.getLogger(__name__)

JOB_FEES = "trade_volume"
JOB_VALIDATE_ORDER = "validate_order"

# A job that waited longer than this is not run anymore: the API has already
# given up on it, and a validate on old prices says nothing.
JOB_MAX_AGE = timedelta(seconds=60)


class JobRunner:
    # Runs jobs from the API with the user's decrypted key. Only the worker
    # holds the private key (ATN-02, ATN-05). One nonce counter per user,
    # because the nonce must keep rising per key (6.4.3).
    def __init__(self, jobs, credentials, api_log, private_key: bytes, client_factory=KrakenRestClient):
        self._jobs = jobs
        self._credentials = credentials
        self._api_log = api_log
        self._private_key = private_key
        self._client_factory = client_factory
        self._nonces: dict[int, NonceCounter] = {}
        self._catalog = PairCatalog(client_factory())

    def run_once(self) -> bool:
        job = self._jobs.claim_next()
        if job is None:
            return False

        try:
            self._jobs.finish(job["id"], result=self._run(job))
        except (KrakenError, KrakenTransportError, ValueError) as error:
            self._jobs.finish(job["id"], error=str(error))
        except Exception as error:
            logger.exception("Job %s failed", job["id"])
            self._jobs.finish(job["id"], error=f"Internal error: {type(error).__name__}")
        return True

    def _client(self, user_id: int):
        encrypted = self._credentials.get_encrypted(user_id)
        if encrypted is None:
            raise ValueError("No Kraken account linked.")

        api_key, api_secret = decrypt_credentials(self._private_key, encrypted)
        nonce = self._nonces.setdefault(user_id, NonceCounter())
        return self._client_factory(
            api_key=api_key,
            api_secret=api_secret,
            nonce=nonce,
            api_log=lambda entry: self._api_log.insert(user_id, entry),
        )

    def _run(self, job: dict) -> dict:
        if datetime.now(timezone.utc) - job["created_at"] > JOB_MAX_AGE:
            raise ValueError("Job expired before the worker picked it up.")

        params = job["params"] or {}
        client = self._client(job["user_id"])
        try:
            if job["kind"] == JOB_FEES:
                return operations.fetch_fees(client, self._catalog, params["symbol"])
            if job["kind"] == JOB_VALIDATE_ORDER:
                return operations.validate_order(
                    client, self._catalog, params["symbol"], params["side"], Decimal(str(params["amount_quote"])),
                )
            raise ValueError(f"Unknown job kind {job['kind']}.")
        finally:
            client.close()


def main():
    from at_poc.repositories import ApiLogRepository, CredentialRepository, JobRepository

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)

    runner = JobRunner(JobRepository(), CredentialRepository(), ApiLogRepository(), config.credential_private_key())
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    logger.info("Automated Trading PoC worker is running (live trading enabled: %s)", config.live_trading_enabled())
    while not stopping:
        if not runner.run_once():
            time.sleep(config.WORKER_POLL_SECONDS)
    logger.info("Automated Trading PoC worker stopped")


if __name__ == "__main__":
    main()
