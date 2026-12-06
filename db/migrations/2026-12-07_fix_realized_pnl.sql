-- One-off data fix. Run AFTER the new backend code is deployed and the worker restarted.
-- The paper-trading code from 2026-11-26 (commit ac6b3f5) stored realised PnL before fees.
-- The closed trades in paper_trades hold the correct net PnL; recompute the totals from them.

BEGIN;

UPDATE paper_sessions s
SET realized_pnl = t.net_pnl,
    updated_at = NOW()
FROM (
    SELECT session_id, SUM(net_pnl) AS net_pnl
    FROM paper_trades
    GROUP BY session_id
) t
WHERE s.id = t.session_id;

UPDATE paper_positions p
SET realized_pnl = t.net_pnl
FROM (
    SELECT session_id, instrument_id, SUM(net_pnl) AS net_pnl
    FROM paper_trades
    GROUP BY session_id, instrument_id
) t
WHERE p.session_id = t.session_id
  AND p.instrument_id = t.instrument_id;

COMMIT;
