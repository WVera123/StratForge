import asyncio
import logging
import os
import signal
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from modules.live_trading import config
from modules.live_trading import operations
from modules.live_trading.kraken.client import KrakenRestClient
from modules.live_trading.kraken.errors import KrakenError, KrakenTransportError
from modules.live_trading.kraken.pairs import PairCatalog
from modules.live_trading.kraken.pool import ClientPool, NoLinkedAccount
from modules.live_trading.version import code_version

logger = logging.getLogger(__name__)

JOB_FEES = "trade_volume"
JOB_START_INFO = "start_info"
JOB_VALIDATE_ORDER = "validate_order"
JOB_RECONCILE = "reconcile"

# A job that waited longer than this is not run anymore: the API has already
# given up on it, and a validate on old prices says nothing.
JOB_MAX_AGE = timedelta(seconds=60)

ORDER_MANAGER_SECONDS = 1.0
RISK_MONITOR_SECONDS = 10.0
RECONCILIATION_SECONDS = 5.0


class JobRunner:
    # Runs jobs from the API with the user's decrypted key. Only the worker
    # holds the private key (ATN-02, ATN-05).
    def __init__(self, jobs, credentials, api_log, private_key: bytes, client_factory=KrakenRestClient, pool=None,
                 reconciler=None):
        self._jobs = jobs
        self._pool = pool or ClientPool(credentials, api_log, private_key, client_factory)
        self._catalog = PairCatalog(self._pool.public_client())
        self._reconciler = reconciler

    def run_once(self) -> bool:
        job = self._jobs.claim_next()
        if job is None:
            return False

        try:
            self._jobs.finish(job["id"], result=self._run(job))
        except NoLinkedAccount as error:
            self._jobs.finish(job["id"], error=str(error))
        except (KrakenError, KrakenTransportError, ValueError) as error:
            self._jobs.finish(job["id"], error=str(error))
        except Exception as error:
            logger.exception("Job %s failed", job["id"])
            self._jobs.finish(job["id"], error=f"Internal error: {type(error).__name__}")
        return True

    def _run(self, job: dict) -> dict:
        if datetime.now(timezone.utc) - job["created_at"] > JOB_MAX_AGE:
            raise ValueError("Job expired before the worker picked it up.")

        params = job["params"] or {}
        if job["kind"] == JOB_RECONCILE:
            # Before a resume (RISK-08) or on request: only the worker has the key.
            if self._reconciler is None:
                raise ValueError("Reconciliation is not available in this worker.")
            return self._reconciler.reconcile(int(job["user_id"]), params.get("trigger", "manual"))

        client = self._pool.client(job["user_id"])
        try:
            if job["kind"] == JOB_FEES:
                return operations.fetch_fees(client, self._catalog, params["symbol"])
            if job["kind"] == JOB_START_INFO:
                return operations.fetch_start_info(client, self._catalog, params["symbol"])
            if job["kind"] == JOB_VALIDATE_ORDER:
                return operations.validate_order(
                    client, self._catalog, params["symbol"], params["side"], Decimal(str(params["amount_quote"])),
                )
            raise ValueError(f"Unknown job kind {job['kind']}.")
        finally:
            client.close()


async def _loop(stop: asyncio.Event, step, interval: float, name: str) -> None:
    # Runs a blocking step in a thread, again and again, until the worker stops.
    while not stop.is_set():
        try:
            busy = await asyncio.to_thread(step)
        except Exception:
            logger.exception("%s failed", name)
            busy = False
        if not busy:
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass


async def run_worker() -> None:
    from modules.market_data.services.market_data_service import market_data_service

    from modules.live_trading.live.engine import LiveTradingService
    from modules.live_trading.live.listener import ExecutionsListener
    from modules.live_trading.live.orders import OrderManager
    from modules.live_trading.live.processing import ExecutionProcessor, auto_pause
    from modules.live_trading.live.reconciliation import ReconciliationService
    from modules.live_trading.live.risk import RiskMonitor
    from modules.live_trading.repositories import ApiLogRepository, CredentialRepository, JobRepository

    pool = ClientPool(CredentialRepository(), ApiLogRepository(), config.credential_private_key())

    # Its own trading session engine with live sessions only. It shares the
    # market data connection with the paper sessions: start() below also
    # registers the paper engine, so one worker runs paper and live.
    engine = LiveTradingService()
    market_data = market_data_service
    market_data.add_candle_listener(engine.on_candle_completed)
    engine.set_quote_provider(market_data.get_quote)
    engine.recover_sessions()

    processor = ExecutionProcessor(engine.repository)
    catalog = PairCatalog(pool.public_client())
    orders = OrderManager(
        engine.repository, pool, catalog, processor,
        engine.execution_service, engine._get_quote,
    )
    reconciler = ReconciliationService(engine.repository, pool, catalog, processor, orders._lookup)
    jobs = JobRunner(JobRepository(), None, None, b"", pool=pool, reconciler=reconciler)
    listener = ExecutionsListener(engine.repository, pool, processor,
                                  on_reconnect=lambda user_id: reconciler.request(user_id, "reconnect"))
    started_at = datetime.now(timezone.utc)
    version = code_version()

    def beat() -> None:
        # The API reports an outage when this stops (6.5.5, RISK-11), and
        # compares the version with its own (RISK-27).
        engine.repository.beat(config.WORKER_NAME, started_at, config.live_trading_enabled(), version)

    def pause(session_id: int, reason: str) -> None:
        with engine.repository.transaction() as tx:
            auto_pause(engine.repository, session_id, reason, tx)

    monitor = RiskMonitor(engine.repository, engine._get_quote, pause)

    # The emergency stop is checked before sessions run again (6.5.4): the
    # order manager handles emergency-stopped sessions in its first round.
    for user_id in {int(s["user_id"]) for s in engine.repository.list_live_sessions(("emergency_stopped",))}:
        logger.warning("Emergency stop active for user %s", user_id)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            # Windows: Ctrl+C raises KeyboardInterrupt instead.
            pass

    logger.info("Trading worker is running (live trading enabled: %s, version %s)",
                config.live_trading_enabled(), version)
    await asyncio.to_thread(beat)

    # Reconciliation after a restart, before any order is sent: every session
    # with a difference is paused (6.4.4, RISK-12).
    for user_id in await asyncio.to_thread(engine.repository.users_with_live_activity):
        try:
            await asyncio.to_thread(reconciler.reconcile, int(user_id), "startup")
        except Exception:
            logger.exception("Startup reconciliation of user %s failed", user_id)

    await market_data.start()
    tasks = [
        asyncio.create_task(_loop(stop, beat, config.HEARTBEAT_SECONDS, "Heartbeat")),
        asyncio.create_task(_loop(stop, reconciler.run_once, RECONCILIATION_SECONDS, "Reconciliation")),
        asyncio.create_task(_loop(stop, jobs.run_once, config.WORKER_POLL_SECONDS, "Job runner")),
        asyncio.create_task(_loop(stop, orders.run_once, ORDER_MANAGER_SECONDS, "Order manager")),
        asyncio.create_task(_loop(stop, monitor.run_once, RISK_MONITOR_SECONDS, "Risk monitor")),
        asyncio.create_task(listener.run(stop)),
    ]
    try:
        await stop.wait()
    finally:
        stop.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await market_data.stop()
        logger.info("Trading worker stopped")


def main():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Trading worker stopped")


if __name__ == "__main__":
    main()
