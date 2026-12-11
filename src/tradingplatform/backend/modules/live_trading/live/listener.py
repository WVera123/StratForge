import asyncio
import json
import logging

import websockets

from modules.live_trading import config

logger = logging.getLogger(__name__)

# Kraken sends a heartbeat about every second; without any message for this
# long the connection is treated as dead and rebuilt (6.4.3).
HEARTBEAT_TIMEOUT_SECONDS = 5
# How often the set of followed users is refreshed.
SUPERVISE_SECONDS = 10
MAX_BACKOFF_SECONDS = 30


def subscribe_message(token: str) -> dict:
    # snap_orders and snap_trades are always sent explicitly, because the
    # documentation contradicts itself on their defaults (6.4.7, point 4).
    return {
        "method": "subscribe",
        "params": {"channel": "executions", "token": token, "snap_orders": True, "snap_trades": True},
    }


class ExecutionsListener:
    # Follows the `executions` feed of every user with live activity, and hands
    # each execution report to the ExecutionProcessor (research document 8.2).
    # A new token is fetched for every connection: a token must be used within
    # 15 minutes of being created (6.4.3).
    def __init__(self, repository, pool, processor, url: str | None = None, connect=websockets.connect,
                 on_reconnect=None):
        self.repository = repository
        self.pool = pool
        self.processor = processor
        self.url = url or config.KRAKEN_WS_AUTH_URL
        self.connect = connect
        # Called with the user id after a reconnect: messages may have been
        # missed, so the worker reconciles that user (6.4.4).
        self.on_reconnect = on_reconnect
        self._tasks: dict[int, asyncio.Task] = {}

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                users = set(await asyncio.to_thread(self.repository.users_with_live_activity))
            except Exception:
                logger.exception("Could not read users with live activity")
                users = set(self._tasks)

            for user_id in users - set(self._tasks):
                self._tasks[user_id] = asyncio.create_task(self._follow(user_id))
            for user_id in set(self._tasks) - users:
                self._tasks.pop(user_id).cancel()

            try:
                await asyncio.wait_for(stop.wait(), timeout=SUPERVISE_SECONDS)
            except asyncio.TimeoutError:
                pass

        for task in self._tasks.values():
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)

    def _token(self, user_id: int) -> str:
        client = self.pool.client(user_id)
        try:
            return client.websocket_token()["token"]
        finally:
            client.close()

    async def _follow(self, user_id: int) -> None:
        failures = 0
        connected_before = False
        while True:
            try:
                token = await asyncio.to_thread(self._token, user_id)
                async with self.connect(self.url) as ws:
                    await ws.send(json.dumps(subscribe_message(token)))
                    logger.info("Following Kraken executions of user %s", user_id)
                    if connected_before and self.on_reconnect:
                        self.on_reconnect(user_id)
                    connected_before = True
                    while True:
                        raw = await asyncio.wait_for(ws.recv(), timeout=HEARTBEAT_TIMEOUT_SECONDS)
                        if await self.dispatch(user_id, raw):
                            failures = 0
            except asyncio.CancelledError:
                raise
            except Exception as error:
                failures += 1
                delay = min(MAX_BACKOFF_SECONDS, 2 ** min(failures, 5))
                logger.warning("Executions feed of user %s lost (%s); reconnecting in %s s", user_id, error, delay)
                await asyncio.sleep(delay)

    async def dispatch(self, user_id: int, raw) -> bool:
        # Returns True for a message that shows the subscription works.
        message = json.loads(raw)

        if message.get("method") == "subscribe" and not message.get("success", True):
            raise RuntimeError(f"Subscription refused: {message.get('error')}")

        if message.get("channel") != "executions":
            return message.get("channel") == "heartbeat"

        for event in message.get("data") or []:
            try:
                await asyncio.to_thread(self.processor.handle_execution, user_id, event)
            except Exception:
                logger.exception("Execution report could not be processed: %s", event.get("exec_id"))
        return True
