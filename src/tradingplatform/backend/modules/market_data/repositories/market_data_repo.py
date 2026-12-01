from datetime import date, datetime, timedelta
from sqlalchemy import text
from database import engine

SUPPORTED_TIMEFRAMES = {"1m", "1h", "1d"}


class MarketDataRepository:
    def get_currencies(self):
        query = text("SELECT id, symbol, base_asset, quote_asset FROM instruments ORDER BY id")
        with engine.connect() as connection:
            return [{"id": row.id, "symbol": row.symbol, "base_asset": row.base_asset,
                     "quote_asset": row.quote_asset} for row in connection.execute(query)]

    def get_market_data_one_currency(self, crypto: int, timeframe: str, start_date=None, end_date=None, limit: int | None = None):
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError("Unsupported timeframe. Use 1m, 1h or 1d.")
        params = {"crypto": crypto, "timeframe": timeframe}
        if start_date is not None:
            params["created_at"] = datetime.strptime(start_date, "%Y-%m-%d") if isinstance(start_date, str) and len(start_date) == 10 else start_date
        if end_date is not None:
            if isinstance(end_date, str) and len(end_date) == 10:
                end_exclusive = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
            elif isinstance(end_date, date) and not isinstance(end_date, datetime):
                end_exclusive = end_date + timedelta(days=1)
            else:
                end_exclusive = end_date
            params["end_date_exclusive"] = end_exclusive
        query = "SELECT instrument_id, timeframe, timestamp, open, high, low, close, volume FROM candles WHERE instrument_id = :crypto AND timeframe = :timeframe"
        if start_date is not None:
            query += " AND timestamp >= :created_at"
        if end_date is not None:
            query += " AND timestamp < :end_date_exclusive"
        query += " ORDER BY timestamp ASC"
        if limit is not None:
            query += " LIMIT :limit"
            params["limit"] = limit
        with engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(text(query), params)]

    def get_recent_market_data_one_currency(self, crypto: int, timeframe: str, limit: int = 1000):
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError("Unsupported timeframe. Use 1m, 1h or 1d.")
        query = text("""
            SELECT timestamp, open, high, low, close, volume FROM (
                SELECT timestamp, open, high, low, close, volume
                FROM candles WHERE instrument_id = :crypto AND timeframe = :timeframe
                ORDER BY timestamp DESC LIMIT :limit
            ) recent ORDER BY timestamp ASC
        """)
        with engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(query, {
                "crypto": crypto, "timeframe": timeframe, "limit": limit,
            })]

    def get_pair_market_data(self, crypto1: int, crypto2: int, timeframe: str, start_date=None, end_date=None, limit: int | None = None):
        if crypto1 == crypto2:
            raise ValueError("Pairs Trading requires two different cryptocurrencies.")
        return (self.get_market_data_one_currency(crypto1, timeframe, start_date, end_date, limit),
                self.get_market_data_one_currency(crypto2, timeframe, start_date, end_date, limit))

    def get_market_data_range(self, crypto: int, timeframe: str):
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError("Unsupported timeframe. Use 1m, 1h or 1d.")
        query = text("SELECT MIN(timestamp) AS min_ts, MAX(timestamp) AS max_ts FROM candles WHERE instrument_id = :crypto AND timeframe = :timeframe")
        with engine.connect() as connection:
            row = connection.execute(query, {"crypto": crypto, "timeframe": timeframe}).fetchone()
        return {"start_date": row.min_ts, "end_date": row.max_ts}

    def upsert_live_candle(self, candle: dict) -> int:
        instrument_query = text("""
            SELECT id FROM instruments WHERE symbol = :symbol OR
                (base_asset = :base_asset AND quote_asset = :quote_asset) LIMIT 1
        """)
        upsert_query = text("""
            INSERT INTO candles (instrument_id, timeframe, timestamp, open, high, low, close, volume)
            VALUES (:instrument_id, :timeframe, :timestamp, :open, :high, :low, :close, :volume)
            ON CONFLICT (instrument_id, timeframe, timestamp) DO UPDATE SET
                high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close, volume = EXCLUDED.volume
        """)
        base, quote = candle["symbol"].split("/")
        with engine.begin() as connection:
            instrument = connection.execute(instrument_query, {
                "symbol": candle["symbol"], "base_asset": base, "quote_asset": quote,
            }).fetchone()
            if instrument is None:
                raise ValueError(f"Instrument not found: {candle['symbol']}")
            instrument_id = int(instrument.id)
            connection.execute(upsert_query, {
                "instrument_id": instrument_id, "timeframe": candle["timeframe"],
                "timestamp": candle["timestamp"], "open": candle["open"],
                "high": candle["high"], "low": candle["low"],
                "close": candle["close"], "volume": candle["volume"],
            })
        return instrument_id
