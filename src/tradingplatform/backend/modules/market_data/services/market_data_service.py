import asyncio
import inspect
import logging
from datetime import datetime, timezone

from modules.market_data.repositories.market_data_repo import MarketDataRepository
from modules.market_data.clients.kraken_websocket_client import KrakenWebSocketClient

logger = logging.getLogger(__name__)


class MarketDataService:
    TIMEFRAME_MAPPING = {1: "1m", 60: "1h", 1440: "1d"}
    TIMEFRAME_SECONDS = {"1m": 60, "1h": 3600, "1d": 86400}

    def __init__(self):
        self.repository = MarketDataRepository()
        self.kraken_client = KrakenWebSocketClient(on_message=self.handle_kraken_message)
        self.client_task = None
        self.candle_listeners = []
        # Most recent candle update per symbol/timeframe. Kept across websocket reconnects.
        self._latest_candles = {}
        self._paper_listener_registered = False

    def add_candle_listener(self, callback):
        if callback not in self.candle_listeners:
            self.candle_listeners.append(callback)

    def remove_candle_listener(self, callback):
        if callback in self.candle_listeners:
            self.candle_listeners.remove(callback)

    def get_currencies(self):
        return self.repository.get_currencies()

    def get_market_data_one_currency(self, crypto: int, timeframe: str):
        return self.repository.get_market_data_one_currency(crypto=crypto, timeframe=timeframe)

    def get_market_data_range(self, crypto: int, timeframe: str):
        return self.repository.get_market_data_range(crypto=crypto, timeframe=timeframe)

    async def start(self):
        # Register lazily to avoid importing paper-trading modules during module initialization.
        if not self._paper_listener_registered:
            try:
                from modules.paper_trading.services.paper_trading_service import paper_trading_service
                self.add_candle_listener(paper_trading_service.on_candle_completed)
                paper_trading_service.recover_sessions()
                self._paper_listener_registered = True
            except ImportError:
                logger.exception("Paper-trading listener could not be registered")
        if self.client_task is None or self.client_task.done():
            logger.info("Starting Kraken market data connection")
            self.client_task = asyncio.create_task(self.kraken_client.connect())

    async def stop(self):
        logger.info("Stopping Kraken market data connection")
        await self.kraken_client.disconnect()
        if self.client_task:
            try:
                await self.client_task
            except asyncio.CancelledError:
                pass
            self.client_task = None

    async def handle_kraken_message(self, message: dict):
        if message.get("channel") != "ohlc":
            return
        for item in message.get("data", []):
            try:
                candle = self.normalize_candle(item)
            
                
                instrument_id = await asyncio.to_thread(self.repository.upsert_live_candle, candle)
                candle["instrument_id"] = instrument_id
                key = (candle["symbol"], candle["timeframe"])
                previous = self._latest_candles.get(key)

                if previous is None:
                    self._latest_candles[key] = candle
                elif candle["timestamp"] == previous["timestamp"]:
                    # Keep the most recent OHLC values for the candle that is still forming.
                    self._latest_candles[key] = candle
                elif candle["timestamp"] > previous["timestamp"]:
                    expected_seconds = self.TIMEFRAME_SECONDS[candle["timeframe"]]
                    elapsed = (candle["timestamp"] - previous["timestamp"]).total_seconds()
                    self._latest_candles[key] = candle
                    if elapsed == expected_seconds:
                        # The previous interval has closed. The current candle's open is the next fill price.
                        for listener in list(self.candle_listeners):
                            try:
                                result = listener(previous, candle)
                                if inspect.isawaitable(result):
                                    await result
                            except Exception:
                                logger.exception("Completed-candle listener failed for %s %s", candle["symbol"], candle["timeframe"])
                    else:
                        logger.warning(
                            "Skipping completed-candle event for %s %s: interval gap %.0f seconds",
                            candle["symbol"], candle["timeframe"], elapsed,
                        )
                else:
                    # Out-of-order websocket updates must not move the active-candle pointer backwards.
                    logger.debug("Ignoring out-of-order candle update for %s %s", candle["symbol"], candle["timeframe"])

                logger.debug("Updated %s %s candle at %s", candle["symbol"], candle["timeframe"], candle["timestamp"])
            except Exception:
                logger.exception("Failed to process Kraken candle: %s", item)

    def normalize_candle(self, item: dict):
        interval = int(item["interval"])
        timeframe = self.TIMEFRAME_MAPPING.get(interval)
        if timeframe is None:
            raise ValueError(f"Unsupported Kraken interval: {interval}")
        timestamp = datetime.fromisoformat(item["interval_begin"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return {
            "symbol": item["symbol"], "timeframe": timeframe, "timestamp": timestamp,
            "open": float(item["open"]), "high": float(item["high"]),
            "low": float(item["low"]), "close": float(item["close"]),
            "volume": float(item["volume"]),
        }

market_data_service = MarketDataService()
