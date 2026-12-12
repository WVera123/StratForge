import asyncio
import inspect
import logging
from datetime import datetime, timezone

from modules.market_data.repositories.market_data_repo import MarketDataRepository
from modules.market_data.clients.kraken_websocket_client import KrakenWebSocketClient

logger = logging.getLogger(__name__)


class MarketDataService:
    TIMEFRAME_MAPPING = {1: "1m", 5: "5m", 15: "15m", 60: "1h", 240: "4h", 1440: "1d"}
    TIMEFRAME_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}

    def __init__(self):
        self.repository = MarketDataRepository()
        self.kraken_client = KrakenWebSocketClient(on_message=self.handle_kraken_message)
        self.client_task = None
        self.candle_listeners = []
        # Most recent candle update per symbol/timeframe. Kept across websocket reconnects.
        self._latest_candles = {}
        self._paper_listener_registered = False
        # Latest best bid/ask per instrument_id (from the ticker channel).
        self._quotes: dict[int, dict] = {}
        self._dirty_quotes: dict[int, dict] = {}
        # Per-minute spread statistics: running totals for the current minute
        # and finished/updated minutes waiting to be written.
        self._spread_buckets: dict[int, dict] = {}
        self._dirty_spreads: dict[tuple[int, datetime], dict] = {}
        self._instrument_ids: dict[str, int] = {}
        self._quote_flush_task = None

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
        # Register lazily to avoid importing trading-session modules during module initialization.
        if not self._paper_listener_registered:
            try:
                from modules.trading.services.session_service import paper_trading_service
                self.add_candle_listener(paper_trading_service.on_candle_completed)
                # Live quotes from memory; the API process reads them from the database.
                paper_trading_service.set_quote_provider(self.get_quote)
                paper_trading_service.recover_sessions()
                self._paper_listener_registered = True
            except ImportError:
                logger.exception("Paper-trading listener could not be registered")
        if self.client_task is None or self.client_task.done():
            logger.info("Starting Kraken market data connection")
            self.client_task = asyncio.create_task(self.kraken_client.connect())
        if self._quote_flush_task is None or self._quote_flush_task.done():
            self._quote_flush_task = asyncio.create_task(self._flush_quotes_loop())

    async def stop(self):
        logger.info("Stopping Kraken market data connection")
        await self.kraken_client.disconnect()
        if self._quote_flush_task:
            self._quote_flush_task.cancel()
            try:
                await self._quote_flush_task
            except asyncio.CancelledError:
                pass
            self._quote_flush_task = None
        await self._flush_quotes()
        if self.client_task:
            try:
                await self.client_task
            except asyncio.CancelledError:
                pass
            self.client_task = None

    # ---------------------------------------------------------------- quotes
    def get_quote(self, instrument_id: int) -> dict | None:
        return self._quotes.get(int(instrument_id))

    async def _instrument_id(self, symbol: str) -> int | None:
        if symbol not in self._instrument_ids:
            instrument_id = await asyncio.to_thread(self.repository.get_instrument_id, symbol)
            if instrument_id is None:
                return None
            self._instrument_ids[symbol] = instrument_id
        return self._instrument_ids[symbol]

    async def handle_ticker_message(self, message: dict):
        for item in message.get("data", []):
            try:
                instrument_id = await self._instrument_id(item["symbol"])
                if instrument_id is None:
                    continue

                timestamp = item.get("timestamp")
                timestamp = (
                    datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    if timestamp else datetime.now(timezone.utc)
                )

                quote = {
                    "instrument_id": instrument_id,
                    "symbol": item["symbol"],
                    "bid": float(item["bid"]),
                    "ask": float(item["ask"]),
                    "bid_qty": float(item.get("bid_qty") or 0),
                    "ask_qty": float(item.get("ask_qty") or 0),
                    "last": float(item["last"]) if item.get("last") is not None else None,
                    "timestamp": timestamp,
                }
                self._quotes[instrument_id] = quote
                self._dirty_quotes[instrument_id] = quote
                self._record_spread(instrument_id, quote)
            except Exception:
                logger.exception("Failed to process Kraken ticker: %s", item)

    def _record_spread(self, instrument_id: int, quote: dict):
        bid, ask = quote["bid"], quote["ask"]
        if bid <= 0 or ask <= 0 or ask < bid:
            return
        spread_bps = (ask - bid) / ((ask + bid) / 2.0) * 10_000.0
        bucket_start = quote["timestamp"].replace(second=0, microsecond=0)

        bucket = self._spread_buckets.get(instrument_id)
        if bucket is None or bucket["bucket_start"] != bucket_start:
            bucket = {"bucket_start": bucket_start, "total": 0.0, "max": 0.0, "samples": 0}
            self._spread_buckets[instrument_id] = bucket

        bucket["total"] += spread_bps
        bucket["max"] = max(bucket["max"], spread_bps)
        bucket["samples"] += 1

        self._dirty_spreads[(instrument_id, bucket_start)] = {
            "instrument_id": instrument_id,
            "bucket_start": bucket_start,
            "avg_spread_bps": bucket["total"] / bucket["samples"],
            "max_spread_bps": bucket["max"],
            "samples": bucket["samples"],
        }

    async def _flush_quotes(self):
        if self._dirty_quotes:
            quotes = list(self._dirty_quotes.values())
            self._dirty_quotes = {}
            try:
                await asyncio.to_thread(self.repository.upsert_quotes, quotes)
            except Exception:
                logger.exception("Failed to store market quotes")

        if self._dirty_spreads:
            stats = list(self._dirty_spreads.values())
            self._dirty_spreads = {}
            try:
                await asyncio.to_thread(self.repository.upsert_spread_stats, stats)
            except Exception:
                logger.exception("Failed to store spread statistics")

    async def _flush_quotes_loop(self):
        # Bid/ask updates arrive many times per second; the database copy
        # (used by the API process, e.g. when a session is stopped) is
        # refreshed once per second.
        while True:
            await asyncio.sleep(1)
            await self._flush_quotes()

    async def handle_kraken_message(self, message: dict):
        if message.get("channel") == "ticker":
            await self.handle_ticker_message(message)
            return
        if message.get("channel") != "ohlc":
            return
        for item in message.get("data", []):
            try:
                candle = self.normalize_candle(item)
            
                
                instrument_id = await asyncio.to_thread(self.repository.upsert_live_candle, candle)
                candle["instrument_id"] = instrument_id
                self._instrument_ids[candle["symbol"]] = instrument_id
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
