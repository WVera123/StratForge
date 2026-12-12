
import asyncio
import json
import logging
import random

import websockets

logger = logging.getLogger(__name__)


class KrakenWebSocketClient:
    WS_URL = "wss://ws.kraken.com/v2"

    SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD", "BTC/EUR", "ETH/EUR", "SOL/EUR"]

    OHLC_INTERVALS = [1, 5, 15, 60, 240, 1440]

    def __init__(self, on_message):
        self.on_message = on_message
        self.running = False

        # One WebSocket connection per subscription key.
        self.websockets = {}

    def _subscriptions(self) -> dict[str, dict]:
        # One WebSocket connection per subscription: an OHLC stream per
        # interval (strategy candles) and one ticker stream (best bid/ask,
        # used as execution price: buy at the ask, sell at the bid).
        subscriptions = {
            f"ohlc-{interval}": {
                "channel": "ohlc",
                "symbol": self.SYMBOLS,
                "interval": interval,
                "snapshot": True,
            }
            for interval in self.OHLC_INTERVALS
        }
        subscriptions["ticker"] = {
            "channel": "ticker",
            "symbol": self.SYMBOLS,
            # Update on every best-bid/offer change, not only on trades.
            "event_trigger": "bbo",
            "snapshot": True,
        }
        return subscriptions

    async def connect(self):
        self.running = True
        subscriptions = self._subscriptions()

        logger.info(
            "Starting Kraken WebSocket connections: %s",
            list(subscriptions),
        )

        await asyncio.gather(
            *[
                self._connect_channel(key, params)
                for key, params in subscriptions.items()
            ]
        )

    async def _connect_channel(self, key, params):
        delay = 1

        while self.running:
            websocket = None

            try:
                logger.info("Connecting to Kraken for %s", key)

                async with websockets.connect(
                    self.WS_URL,
                    ping_interval=20,
                    ping_timeout=20,
                ) as websocket:

                    self.websockets[key] = websocket
                    delay = 1

                    await websocket.send(json.dumps({
                        "method": "subscribe",
                        "params": params,
                    }))

                    await self._listen(websocket, key)

            except asyncio.CancelledError:
                raise

            except Exception as exc:
                if not self.running:
                    break

                logger.error(
                    "Kraken connection lost for %s: %s",
                    key,
                    exc,
                )

                await asyncio.sleep(
                    delay + random.uniform(0, delay * 0.1)
                )

                delay = min(delay * 2, 60)

            finally:
                if self.websockets.get(key) is websocket:
                    self.websockets.pop(key, None)

    async def _listen(self, websocket, key):
        async for message in websocket:
            try:
                data = json.loads(message)
                await self.on_message(data)

            except json.JSONDecodeError:
                logger.warning(
                    "Ignoring invalid Kraken WebSocket JSON for %s",
                    key,
                )

            except Exception:
                logger.exception(
                    "Error processing Kraken WebSocket message for %s",
                    key,
                )

    async def disconnect(self):
        self.running = False

        websockets_to_close = list(self.websockets.values())

        if websockets_to_close:
            await asyncio.gather(
                *[
                    websocket.close()
                    for websocket in websockets_to_close
                ],
                return_exceptions=True,
            )

        self.websockets.clear()

        logger.info("All Kraken WebSocket connections stopped")
