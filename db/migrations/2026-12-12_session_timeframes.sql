-- Run once on the existing database, after 2026-12-12_strategy_position_sizing.sql.
-- Paper and live sessions accept the same timeframes as strategies and
-- backtests: 1m, 5m, 15m, 1h, 4h and 1d.
--
-- Run it as the owner of the tables.

BEGIN;

ALTER TABLE trading_sessions
    DROP CONSTRAINT IF EXISTS trading_sessions_timeframe_check;

ALTER TABLE trading_sessions
    ADD CONSTRAINT trading_sessions_timeframe_check
    CHECK (timeframe IN ('1m','5m','15m','1h','4h','1d'));

COMMIT;
