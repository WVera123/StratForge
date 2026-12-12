-- Run once on the existing database, after 2026-12-12_strategy_position_sizing.sql.
-- Adds the BTC/EUR pair, so a strategy can trade with euros on Kraken.
--
-- instruments.symbol becomes the full pair ("BTC/USD" instead of "BTC"):
-- "BTC" alone can no longer tell BTC/USD and BTC/EUR apart, and the order
-- limits table (order_limits.py) is keyed by the full pair.
--
-- Run it as the owner of the tables. After it, restart the worker so it also
-- subscribes to BTC/EUR, and import the history with
-- scripts/import_kraken_csv.py and scripts/generate_timeframes.py.

BEGIN;

UPDATE instruments
SET symbol = base_asset || '/' || quote_asset
WHERE symbol IN ('BTC', 'ETH', 'SOL');

INSERT INTO instruments (symbol, base_asset, quote_asset)
VALUES ('BTC/EUR', 'BTC', 'EUR')
ON CONFLICT (symbol) DO NOTHING;

COMMIT;
