
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

SRC_ROOT = Path(__file__).resolve().parents[3]

if str(SRC_ROOT) not in sys.path:
    sys.path.append(str(SRC_ROOT))

from tradingplatform.backend.database import engine

CSV_PATH = Path("docs/ETHUSD_1Q1.csv")

INSTRUMENT_SYMBOL = "ETH/USD"
TIMEFRAME = "1m"

CHUNK_SIZE = 5000

def prepare_dataframe():

    print(f"Reading CSV: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    df.columns = df.columns.str.lower().str.strip()

    required_columns = [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume"
    ]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing CSV columns: {missing_columns}"
        )

    df["timestamp"] = pd.to_datetime(
        pd.to_numeric(df["timestamp"], errors="raise"),
        unit="s",
        utc=True
    )

    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "volume"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="raise"
        )

    df = df.dropna(
        subset=required_columns
    )

    # Remove duplicates inside the CSV itself.
    before = len(df)

    df = df.drop_duplicates(
        subset=["timestamp"],
        keep="last"
    )

    duplicates_removed = before - len(df)

    df["timeframe"] = TIMEFRAME

    print(f"CSV rows: {before}")
    print(f"Duplicates inside CSV removed: {duplicates_removed}")

    return df

def get_instrument_id(connection):

    result = connection.execute(
        text("""
            SELECT id
            FROM instruments
            WHERE symbol = :symbol
        """),
        {
            "symbol": INSTRUMENT_SYMBOL
        }
    )

    instrument_id = result.scalar_one_or_none()

    if instrument_id is None:
        raise ValueError(
            f"Instrument {INSTRUMENT_SYMBOL} not found in database."
        )

    return instrument_id

def import_candles():

    df = prepare_dataframe()

    if df.empty:
        print("No candles to import.")
        return

    inserted_count = 0

    print("Starting database import...")

    with engine.begin() as connection:

        instrument_id = get_instrument_id(connection)

        df["instrument_id"] = instrument_id

        df = df[
            [
                "instrument_id",
                "timeframe",
                "timestamp",
                "open",
                "high",
                "low",
                "close",
                "volume"
            ]
        ]

        # Create a temporary staging table.
        # It is automatically dropped when the transaction commits.
        connection.execute(
            text("""
                CREATE TEMP TABLE candle_import_staging
                (LIKE candles INCLUDING DEFAULTS)
                ON COMMIT DROP
            """)
        )

        # Insert CSV data into the staging table.
        df.to_sql(
            "candle_import_staging",
            connection,
            if_exists="append",
            index=False,
            chunksize=CHUNK_SIZE,
            method="multi"
        )

        # Insert only candles that do not already exist.
        result = connection.execute(
            text("""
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
                    timeframe,
                    timestamp,
                    open,
                    high,
                    low,
                    close,
                    volume

                FROM candle_import_staging

                ON CONFLICT (
                    instrument_id,
                    timeframe,
                    timestamp
                )

                DO NOTHING
            """)
        )

        inserted_count = result.rowcount

    skipped_count = len(df) - inserted_count

    print()
    print("Import completed successfully.")
    print(f"Rows in CSV: {len(df)}")
    print(f"New candles inserted: {inserted_count}")
    print(f"Existing candles skipped: {skipped_count}")


if __name__ == "__main__":

    import_candles()
