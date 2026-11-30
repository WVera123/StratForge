
import sys
from pathlib import Path

from sqlalchemy import text

SRC_ROOT = Path(__file__).resolve().parents[3]

if str(SRC_ROOT) not in sys.path:
    sys.path.append(str(SRC_ROOT))

from tradingplatform.backend.database import engine

TARGET_TIMEFRAMES = {
    "1h": "hour",
    "1d": "day",
}

def generate_timeframe(timeframe: str, trunc_unit: str):

    print(f"Generating {timeframe} candles...")

    # UTC-based grouping.
    utc_timestamp = (
        f"date_trunc('{trunc_unit}', "
        "timestamp AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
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

    with engine.begin() as connection:

        result = connection.execute(
            query,
            {
                "timeframe": timeframe
            }
        )

    print(
        f"Finished {timeframe}: "
        f"{result.rowcount} rows inserted/updated."
    )


def main():

    print("Starting candle timeframe generation...")
    print("Source timeframe: 1m")
    print("Target timeframes: 1h, 1d")
    print("Timezone: UTC")
    print()

    for timeframe, trunc_unit in TARGET_TIMEFRAMES.items():

        generate_timeframe(
            timeframe=timeframe,
            trunc_unit=trunc_unit
        )

    print()
    print("All timeframes generated successfully.")


if __name__ == "__main__":
    main()