
import asyncio
import json
import logging
import random

import websockets

logger = logging.getLogger(__name__)


class KrakenWebSocketClient:
    WS_URL = "wss://ws.kraken.com/v2"

    SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]

    OHLC_INTERVALS = [1, 60, 1440]

    def __init__(self, on_message):
        self.on_message = on_message
        self.running = False

        # One WebSocket connection per OHLC interval.
        self.websockets = {}

    async def connect(self):
        self.running = True

        logger.info(
            "Starting Kraken WebSocket connections for intervals: %s",
            self.OHLC_INTERVALS,
        )

        await asyncio.gather(
            *[
                self._connect_interval(interval)
                for interval in self.OHLC_INTERVALS
            ]
        )

    async def _connect_interval(self, interval):
        delay = 1

        while self.running:
            websocket = None

            try:
                logger.info(
                    "Connecting to Kraken for OHLC interval: %s minutes",
                    interval,
                )

                async with websockets.connect(
                    self.WS_URL,
                    ping_interval=20,
                    ping_timeout=20,
                ) as websocket:

                    self.websockets[interval] = websocket
                    delay = 1

                    await self._subscribe(websocket, interval)

                    await self._listen(websocket, interval)

            except asyncio.CancelledError:
                raise

            except Exception as exc:
                if not self.running:
                    break

                logger.error(
                    "Kraken connection lost for interval %s: %s",
                    interval,
                    exc,
                )

                await asyncio.sleep(
                    delay + random.uniform(0, delay * 0.1)
                )

                delay = min(delay * 2, 60)

            finally:
                if self.websockets.get(interval) is websocket:
                    self.websockets.pop(interval, None)

    async def _subscribe(self, websocket, interval):
        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "ohlc",
                "symbol": self.SYMBOLS,
                "interval": interval,
                "snapshot": True,
            },
        }

        await websocket.send(json.dumps(subscription))

    async def _listen(self, websocket, interval):
        async for message in websocket:
            try:
                data = json.loads(message)
                await self.on_message(data)

            except json.JSONDecodeError:
                logger.warning(
                    "Ignoring invalid Kraken WebSocket JSON "
                    "for interval %s",
                    interval,
                )

            except Exception:
                logger.exception(
                    "Error processing Kraken WebSocket message "
                    "for interval %s",
                    interval,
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
