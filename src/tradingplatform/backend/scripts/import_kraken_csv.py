import argparse
import io
import sys
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import text

SRC_ROOT = Path(__file__).resolve().parents[3]

if str(SRC_ROOT) not in sys.path:
    sys.path.append(str(SRC_ROOT))

from tradingplatform.backend.database import engine

# Imports Kraken's downloadable OHLCVT history (e.g. XBTEUR_1.csv) as 1m
# candles. Columns: timestamp (Unix seconds), open, high, low, close, volume
# and optionally trades, which is left out. The full-history files have no
# header; the quarterly files start with "Timestamp,Open,..." which is skipped.
#
# Usage, from backend/:
#   python scripts/import_kraken_csv.py BTC/EUR docs/XBTEUR_1.csv
# Afterwards build the other timeframes for this pair only:
#   python scripts/generate_timeframes.py --symbol BTC/EUR
#
# Candles that already exist are kept (ON CONFLICT DO NOTHING), so a run
# can be repeated, and it does not overwrite candles from the live worker.

COLUMNS = ["timestamp", "open", "high", "low", "close", "volume", "trades"]
CANDLE_COLUMNS = ["instrument_id", "timeframe", "timestamp", "open", "high", "low", "close", "volume"]
CHUNK_ROWS = 500_000
TIMEFRAME = "1m"


def instrument_id_for(symbol: str) -> int:
    base, _, quote = symbol.upper().partition("/")
    if not base or not quote:
        raise SystemExit(f"Give the pair as BASE/QUOTE, e.g. BTC/EUR (got {symbol!r}).")

    with engine.connect() as connection:
        instrument_id = connection.execute(text("""
            SELECT id FROM instruments
            WHERE symbol = :symbol OR (base_asset = :base AND quote_asset = :quote)
            LIMIT 1
        """), {"symbol": f"{base}/{quote}", "base": base, "quote": quote}).scalar_one_or_none()

    if instrument_id is None:
        raise SystemExit(f"Instrument {base}/{quote} not found. Run the migration that adds it first.")

    return int(instrument_id)


def has_header(csv_path: Path) -> bool:
    with csv_path.open(encoding="utf-8-sig") as file:
        first = file.readline().split(",", 1)[0].strip()
    return not first.isdigit()


def prepare_chunk(chunk: pd.DataFrame, instrument_id: int) -> pd.DataFrame:
    chunk = chunk.dropna(subset=["timestamp", "open", "high", "low", "close", "volume"])
    chunk = chunk.drop_duplicates(subset=["timestamp"], keep="last")
    chunk["timestamp"] = pd.to_datetime(chunk["timestamp"].astype("int64"), unit="s", utc=True)
    chunk["instrument_id"] = instrument_id
    chunk["timeframe"] = TIMEFRAME
    return chunk[CANDLE_COLUMNS]


def import_chunk(chunk: pd.DataFrame) -> int:
    buffer = io.StringIO()
    chunk.to_csv(buffer, index=False, header=False, date_format="%Y-%m-%d %H:%M:%S%z")
    buffer.seek(0)

    # One transaction per chunk: an interrupted run keeps the finished chunks.
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TEMP TABLE candle_import_staging
            (LIKE candles INCLUDING DEFAULTS)
            ON COMMIT DROP
        """))
        cursor = connection.connection.dbapi_connection.cursor()
        try:
            cursor.copy_expert(
                f"COPY candle_import_staging ({', '.join(CANDLE_COLUMNS)}) FROM STDIN WITH CSV",
                buffer,
            )
        finally:
            cursor.close()
        result = connection.execute(text(f"""
            INSERT INTO candles ({', '.join(CANDLE_COLUMNS)})
            SELECT {', '.join(CANDLE_COLUMNS)} FROM candle_import_staging
            ON CONFLICT (instrument_id, timeframe, timestamp) DO NOTHING
        """))
    return result.rowcount


def main():
    parser = argparse.ArgumentParser(description="Import Kraken OHLCVT CSV files as 1m candles.")
    parser.add_argument("symbol", help="Pair as in the instruments table, e.g. BTC/EUR.")
    parser.add_argument("csv", nargs="+", type=Path, help="Kraken 1-minute CSV file(s).")
    args = parser.parse_args()

    instrument_id = instrument_id_for(args.symbol)
    print(f"Importing {args.symbol.upper()} into instrument {instrument_id}")

    total_rows = 0
    total_inserted = 0

    for csv_path in args.csv:
        if not csv_path.is_file():
            raise SystemExit(f"File not found: {csv_path}")

        skip = 1 if has_header(csv_path) else 0
        print(f"Reading {csv_path}" + (" (skipping its header)" if skip else ""))
        for chunk in pd.read_csv(csv_path, header=None, names=COLUMNS[:6], skiprows=skip,
                                 usecols=range(6), chunksize=CHUNK_ROWS):
            started = time.monotonic()
            chunk = prepare_chunk(chunk, instrument_id)
            if chunk.empty:
                continue
            inserted = import_chunk(chunk)
            total_rows += len(chunk)
            total_inserted += inserted
            print(
                f"  {chunk['timestamp'].iloc[0]:%Y-%m-%d} .. {chunk['timestamp'].iloc[-1]:%Y-%m-%d}: "
                f"{inserted} of {len(chunk)} new ({time.monotonic() - started:.1f}s)",
                flush=True,
            )

    print()
    print(f"Rows read: {total_rows}")
    print(f"New candles inserted: {total_inserted}")
    print(f"Existing candles skipped: {total_rows - total_inserted}")


if __name__ == "__main__":
    main()
