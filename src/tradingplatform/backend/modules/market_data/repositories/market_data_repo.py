from datetime import date, datetime, timedelta
import io
import re
import pandas as pd
from sqlalchemy import text
from database import engine

SUPPORTED_TIMEFRAMES = {"1m", "5m", "15m", "1h", "4h", "1d"}


class MarketDataRepository:
    def get_currencies(self):
        query = text("SELECT id, symbol, base_asset, quote_asset FROM instruments ORDER BY id")
        with engine.connect() as connection:
            return [{"id": row.id, "symbol": row.symbol, "base_asset": row.base_asset,
                     "quote_asset": row.quote_asset} for row in connection.execute(query)]

    def get_market_data_one_currency(self, crypto: int, timeframe: str, start_date=None, end_date=None, limit: int | None = None):
        query, params = self._candle_query(crypto, timeframe, start_date, end_date, limit)
        with engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(text(query), params)]

    def get_market_data_frame(self, crypto: int, timeframe: str, start_date=None, end_date=None, limit: int | None = None):
        # Same candles as get_market_data_one_currency, for backtests over
        # hundreds of thousands of 1m candles. Postgres streams them with COPY
        # as CSV (prices as float8, timestamp as epoch milliseconds) and pandas
        # parses that in C. Fetching rows through psycopg2 builds a Decimal per
        # price and a datetime per candle, which was about twice as slow.
        query, params = self._candle_query(crypto, timeframe, start_date, end_date, limit, as_float=True)
        # ":name" placeholders -> psycopg2's "%(name)s" for mogrify.
        psycopg_query = re.sub(r"(?<![:\w]):(\w+)", r"%(\1)s", query)
        buffer = io.StringIO()
        with engine.connect() as connection:
            cursor = connection.connection.dbapi_connection.cursor()
            try:
                select = cursor.mogrify(psycopg_query, params).decode()
                cursor.copy_expert(f"COPY ({select}) TO STDOUT WITH CSV HEADER", buffer)
            finally:
                cursor.close()
        buffer.seek(0)
        # Explicit float64: whole-number prices would otherwise become int64.
        frame = pd.read_csv(buffer, dtype={
            "timestamp_ms": "int64", "open": "float64", "high": "float64",
            "low": "float64", "close": "float64", "volume": "float64",
        })
        frame["timestamp"] = pd.to_datetime(frame.pop("timestamp_ms"), unit="ms", utc=True)
        return frame[["timestamp", "open", "high", "low", "close", "volume"]]

    def _candle_query(self, crypto: int, timeframe: str, start_date=None, end_date=None, limit: int | None = None, as_float: bool = False):
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError("Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d.")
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
        if as_float:
            columns = (
                "CAST(EXTRACT(EPOCH FROM timestamp) * 1000 AS bigint) AS timestamp_ms, "
                "CAST(open AS float8) AS open, CAST(high AS float8) AS high, CAST(low AS float8) AS low, "
                "CAST(close AS float8) AS close, CAST(volume AS float8) AS volume"
            )
        else:
            columns = "instrument_id, timeframe, timestamp, open, high, low, close, volume"
        query = f"SELECT {columns} FROM candles WHERE instrument_id = :crypto AND timeframe = :timeframe"
        if start_date is not None:
            query += " AND timestamp >= :created_at"
        if end_date is not None:
            query += " AND timestamp < :end_date_exclusive"
        query += " ORDER BY timestamp ASC"
        if limit is not None:
            query += " LIMIT :limit"
            params["limit"] = limit
        return query, params

    def get_recent_market_data_one_currency(self, crypto: int, timeframe: str, limit: int = 1000):
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError("Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d.")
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
            raise ValueError("Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d.")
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

    # ------------------------------------------------------------- quotes
    def get_instrument_id(self, symbol: str) -> int | None:
        # Kraken symbol such as "BTC/USD" -> instruments.id
        base, _, quote = symbol.partition("/")
        query = text("""
            SELECT id FROM instruments WHERE symbol = :symbol OR
                (base_asset = :base_asset AND quote_asset = :quote_asset) LIMIT 1
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {
                "symbol": symbol, "base_asset": base, "quote_asset": quote,
            }).fetchone()
        return int(row.id) if row else None

    def upsert_quotes(self, quotes: list[dict]) -> None:
        # Latest best bid/ask per instrument (one row per instrument).
        if not quotes:
            return
        query = text("""
            INSERT INTO market_quotes (instrument_id, bid, ask, bid_qty, ask_qty, last, quoted_at, updated_at)
            VALUES (:instrument_id, :bid, :ask, :bid_qty, :ask_qty, :last, :quoted_at, NOW())
            ON CONFLICT (instrument_id) DO UPDATE SET
                bid = EXCLUDED.bid, ask = EXCLUDED.ask,
                bid_qty = EXCLUDED.bid_qty, ask_qty = EXCLUDED.ask_qty,
                last = EXCLUDED.last, quoted_at = EXCLUDED.quoted_at,
                updated_at = NOW()
        """)
        with engine.begin() as connection:
            connection.execute(query, [
                {
                    "instrument_id": q["instrument_id"], "bid": q.get("bid"), "ask": q.get("ask"),
                    "bid_qty": q.get("bid_qty"), "ask_qty": q.get("ask_qty"),
                    "last": q.get("last"), "quoted_at": q["timestamp"],
                }
                for q in quotes
            ])

    def upsert_spread_stats(self, stats: list[dict]) -> None:
        # One row per instrument per minute. The worker keeps the running
        # totals for the minute, so a newer value replaces the older one.
        if not stats:
            return
        query = text("""
            INSERT INTO market_spread_stats (instrument_id, bucket_start, avg_spread_bps, max_spread_bps, samples)
            VALUES (:instrument_id, :bucket_start, :avg_spread_bps, :max_spread_bps, :samples)
            ON CONFLICT (instrument_id, bucket_start) DO UPDATE SET
                avg_spread_bps = EXCLUDED.avg_spread_bps,
                max_spread_bps = EXCLUDED.max_spread_bps,
                samples = EXCLUDED.samples
        """)
        with engine.begin() as connection:
            connection.execute(query, stats)

    def get_spread_estimate(self, instrument_id: int, days: int = 30) -> dict | None:
        # Median of the per-minute average spreads over the last `days` days.
        query = text("""
            SELECT
                percentile_cont(0.5) WITHIN GROUP (ORDER BY avg_spread_bps) AS spread_bps,
                COUNT(*) AS minutes
            FROM market_spread_stats
            WHERE instrument_id = :instrument_id
              AND bucket_start >= NOW() - make_interval(days => :days)
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {"instrument_id": instrument_id, "days": int(days)}).fetchone()
        if not row or row.spread_bps is None:
            return None
        return {"spread_bps": float(row.spread_bps), "minutes": int(row.minutes)}

    def get_latest_quote(self, instrument_id: int) -> dict | None:
        query = text("""
            SELECT instrument_id, bid, ask, bid_qty, ask_qty, last, quoted_at AS timestamp
            FROM market_quotes WHERE instrument_id = :instrument_id
        """)
        with engine.connect() as connection:
            row = connection.execute(query, {"instrument_id": instrument_id}).fetchone()
        return dict(row._mapping) if row else None
