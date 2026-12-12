
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

SRC_ROOT = Path(__file__).resolve().parents[3]

if str(SRC_ROOT) not in sys.path:
    sys.path.append(str(SRC_ROOT))

from tradingplatform.backend.database import engine

# Bucket size per target timeframe. date_bin starts every bucket at a
# multiple of the size counted from 2000-01-01 00:00 UTC, so a 15m candle
# starts at :00, :15, :30 or :45 and a 1d candle at 00:00 UTC, like Kraken.
TARGET_TIMEFRAMES = {
    "5m": "5 minutes",
    "15m": "15 minutes",
    "1h": "1 hour",
    "4h": "4 hours",
    "1d": "1 day",
}

def generate_timeframe(timeframe: str, bucket: str, instrument_id: int | None = None):

    print(f"Generating {timeframe} candles...")

    utc_timestamp = (
        f"date_bin(INTERVAL '{bucket}', timestamp, "
        "TIMESTAMPTZ '2000-01-01 00:00:00+00')"
    )

    query = text(f"""
        INSERT INTO candles (
            instrument_id,
            timeframe,
            timestamp,
            open,
            high,
            low,
            close,
            volume
        )

        SELECT
            instrument_id,

            :timeframe AS timeframe,

            {utc_timestamp} AS timestamp,

            (
                array_agg(
                    open
                    ORDER BY timestamp ASC
                )
            )[1] AS open,

            MAX(high) AS high,

            MIN(low) AS low,

            (
                array_agg(
                    close
                    ORDER BY timestamp DESC
                )
            )[1] AS close,

            SUM(volume) AS volume

        FROM candles

        WHERE timeframe = '1m'
          AND instrument_id = :instrument_id
          AND timestamp >= :chunk_start
          AND timestamp < :chunk_end

        GROUP BY
            instrument_id,
            {utc_timestamp}

        ON CONFLICT (
            instrument_id,
            timeframe,
            timestamp
        )

        DO UPDATE SET

            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            volume = EXCLUDED.volume
    """)

    # One asset and one year per transaction: a year boundary is also a
    # bucket boundary for every target timeframe, so no candle is split.
    # Each chunk is committed on its own, so an interrupted run keeps the
    # finished chunks and can simply be started again.
    with engine.connect() as connection:
        years = connection.execute(text("""
            SELECT instrument_id,
                   EXTRACT(YEAR FROM MIN(timestamp) AT TIME ZONE 'UTC')::int AS first_year,
                   EXTRACT(YEAR FROM MAX(timestamp) AT TIME ZONE 'UTC')::int AS last_year
            FROM candles
            WHERE timeframe = '1m'
              AND (CAST(:instrument_id AS integer) IS NULL OR instrument_id = :instrument_id)
            GROUP BY instrument_id
            ORDER BY instrument_id
        """), {"instrument_id": instrument_id}).fetchall()

    total = 0

    for instrument_id, first_year, last_year in years:
        for year in range(first_year, last_year + 1):
            started = time.monotonic()

            with engine.begin() as connection:
                result = connection.execute(query, {
                    "timeframe": timeframe,
                    "instrument_id": instrument_id,
                    "chunk_start": datetime(year, 1, 1, tzinfo=timezone.utc),
                    "chunk_end": datetime(year + 1, 1, 1, tzinfo=timezone.utc),
                })

            total += result.rowcount
            print(
                f"  {timeframe} instrument {instrument_id} {year}: "
                f"{result.rowcount} rows ({time.monotonic() - started:.1f}s)",
                flush=True,
            )

    print(f"Finished {timeframe}: {total} rows inserted/updated.")


def instrument_id_for(symbol: str) -> int:
    base, _, quote = symbol.upper().partition("/")

    with engine.connect() as connection:
        instrument_id = connection.execute(text("""
            SELECT id FROM instruments
            WHERE symbol = :symbol OR (base_asset = :base AND quote_asset = :quote)
            LIMIT 1
        """), {"symbol": symbol.upper(), "base": base, "quote": quote}).scalar_one_or_none()

    if instrument_id is None:
        raise SystemExit(f"Instrument {symbol} not found.")

    return int(instrument_id)


# Usage: python generate_timeframes.py [5m 15m 1h 4h 1d] [--symbol BTC/EUR]
# Without timeframes every target timeframe is (re)built; without --symbol
# every instrument.
def main():

    parser = argparse.ArgumentParser(description="Build higher timeframes from the 1m candles.")
    parser.add_argument("timeframes", nargs="*", help=f"Choose from {list(TARGET_TIMEFRAMES)}.")
    parser.add_argument("--symbol", help="Only this pair, e.g. BTC/EUR.")
    args = parser.parse_args()

    requested = args.timeframes or list(TARGET_TIMEFRAMES)
    unknown = [timeframe for timeframe in requested if timeframe not in TARGET_TIMEFRAMES]

    if unknown:
        raise SystemExit(f"Unknown timeframe(s): {unknown}. Choose from {list(TARGET_TIMEFRAMES)}.")

    instrument_id = instrument_id_for(args.symbol) if args.symbol else None

    print("Starting candle timeframe generation...")
    print("Source timeframe: 1m")
    print(f"Target timeframes: {', '.join(requested)}")
    print(f"Instruments: {args.symbol.upper() if args.symbol else 'all'}")
    print("Timezone: UTC")
    print()

    for timeframe in requested:

        generate_timeframe(
            timeframe=timeframe,
            bucket=TARGET_TIMEFRAMES[timeframe],
            instrument_id=instrument_id,
        )

    print()
    print("All timeframes generated successfully.")


if __name__ == "__main__":
    main()