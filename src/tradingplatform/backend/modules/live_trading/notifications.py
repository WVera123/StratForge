# Notification Service (research document 6.5.5, 6.5.6, 8.2). Runs in the API,
# not in the worker: it must notice and report that the worker is down.
# Notifications are shown in the app. Email is not part of the PoC yet; the
# notifications that would be emailed are marked with action_required.
import logging
from datetime import datetime, timezone

from modules.live_trading import config

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, repository, clock=lambda: datetime.now(timezone.utc)):
        self.repository = repository
        self.clock = clock

    def run_once(self) -> None:
        try:
            self.check_worker()
        except Exception:
            logger.exception("Worker heartbeat check failed")

    def worker_status(self) -> dict:
        beat = self.repository.get_heartbeat(config.WORKER_NAME)
        if beat is None:
            return {"alive": False, "last_seen": None, "seconds_ago": None, "live_trading_enabled": None}
        now = beat.get("db_now") or self.clock()
        seconds = (now - beat["last_seen"]).total_seconds()
        return {
            "alive": seconds <= config.HEARTBEAT_TIMEOUT_SECONDS,
            "last_seen": beat["last_seen"],
            "seconds_ago": round(seconds, 1),
            "started_at": beat["started_at"],
            "live_trading_enabled": beat["live_trading_enabled"],
        }

    def check_worker(self) -> None:
        # RISK-11: an outage is reported within 60 seconds to every user with
        # an active live session, once per outage (dedup on the last beat).
        status = self.worker_status()
        if status["alive"]:
            return
        users = self.repository.users_with_active_live_sessions()
        if not users:
            return
        last_seen = status["last_seen"]
        since = f"since {last_seen:%Y-%m-%d %H:%M:%S} UTC" if last_seen else "it has not started"
        for user_id in users:
            if self.repository.add_notification(
                int(user_id), "worker_down", "StratForge live trading is not running",
                f"The worker that places your live orders is not running ({since}). Open positions are not "
                "followed. If needed, cancel orders or sell on Kraken yourself, or revoke the API key.",
                action_required=True, dedup_key=f"worker_down:{last_seen.isoformat() if last_seen else 'never'}",
            ):
                logger.warning("Worker down: user %s notified", user_id)
