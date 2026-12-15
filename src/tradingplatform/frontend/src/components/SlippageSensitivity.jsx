import { useState } from "react";
import { apiFetch } from "../helpers/auth";

// Re-runs the event-driven backtest at several slippage levels and shows how
// return degrades, plus the break-even slippage where net profit hits zero.

const DEFAULT_BPS = "0, 5, 10, 25, 50, 100";

const money = (value, currency = "USD") =>
  value == null || !Number.isFinite(Number(value))
    ? "—"
    : Number(value).toLocaleString(undefined, { style: "currency", currency, maximumFractionDigits: 2 });

const pct = (value, digits = 2) =>
  value == null || !Number.isFinite(Number(value)) ? "—" : `${Number(value).toFixed(digits)}%`;

const num = (value, digits = 2) =>
  value == null || !Number.isFinite(Number(value)) ? "—" : Number(value).toFixed(digits);

const parseBps = (text) =>
  [...new Set(
    text
      .split(/[,\s]+/)
      .map((part) => Number(part))
      .filter((value) => Number.isFinite(value) && value >= 0 && value <= 1000)
  )].sort((a, b) => a - b);

function ReturnBar({ value, maxAbs }) {
  const v = Number(value);
  if (!Number.isFinite(v) || maxAbs <= 0) return null;
  const width = Math.min(50, (Math.abs(v) / maxAbs) * 50);
  return (
    <span className="slip-bar" aria-hidden="true">
      <span className="slip-bar__zero" />
      <span
        className={`slip-bar__fill ${v >= 0 ? "slip-bar__fill--pos" : "slip-bar__fill--neg"}`}
        style={v >= 0 ? { left: "50%", width: `${width}%` } : { right: "50%", width: `${width}%` }}
      />
    </span>
  );
}

export default function SlippageSensitivity({
  BASE_URL,
  strategyId,
  startDate,
  endDate,
  positionSizing,
  positionAllocation,
  initialCapital,
  currency = "USD",
}) {
  const [bpsText, setBpsText] = useState(DEFAULT_BPS);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [data, setData] = useState(null);

  const canRun = strategyId && startDate && endDate && !loading;

  const run = async () => {
    const levels = parseBps(bpsText);
    if (!levels.length || levels.length > 12) {
      setError("Enter between 1 and 12 slippage levels in basis points (0–1000).");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await apiFetch(`${BASE_URL}/backtests/sensitivity/slippage`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          strategy_id: Number(strategyId),
          start_date: startDate,
          end_date: endDate,
          slippage_bps: levels,
          position_sizing: positionSizing,
          position_allocation: Number(positionAllocation),
          initial_capital: Number(initialCapital),
        }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(body?.detail || `Sensitivity analysis failed (${response.status}).`);
      }
      setData(body);
    } catch (err) {
      setError(err.message || "Sensitivity analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const rows = data?.results ?? [];
  const maxAbs = Math.max(0, ...rows.map((row) => Math.abs(Number(row.total_return_percentage) || 0)));
  const breakEven = data?.break_even_slippage_bps;
  const allProfitable = rows.length > 0 && rows.every((row) => Number(row.total_return) > 0);
  const lowestBps = rows.length ? Math.min(...rows.map((row) => Number(row.slippage_bps))) : 0;
  const depletedRows = rows.filter((row) => row.depleted_at);
  const shortDate = (value) => (value ? new Date(value).toLocaleDateString() : "—");

  return (
    <section className="sf-card slip-sensitivity">
      <header className="slip-sensitivity__header">
        <div>
          <h3>Slippage sensitivity</h3>
          <p>
            Re-runs this strategy over {startDate ?? "—"} – {endDate ?? "—"} with the same signals and
            the {data ? pct(data.taker_fee_percentage, 3) : "configured"} taker fee
            {data?.spread_details?.length
              ? ` and a ${data.spread_details.map((item) => `${num(item.spread_bps, 2)} bps`).join(" / ")} spread`
              : " and the configured spread"}
            , changing only slippage.
          </p>
        </div>
        <div className="slip-sensitivity__controls">
          <label>
            <span>Slippage levels (bps)</span>
            <input value={bpsText} onChange={(event) => setBpsText(event.target.value)} />
          </label>
          <button type="button" onClick={run} disabled={!canRun} className="sf-button sf-button--primary">
            {loading ? "Running…" : data ? "Re-run" : "Run analysis"}
          </button>
        </div>
      </header>

      {error && <div className="slip-sensitivity__error">{error}</div>}

      {data && (
        <>
          <div className="slip-sensitivity__hero">
            <span>Break-even slippage</span>
            <strong>
              {breakEven != null
                ? `${num(breakEven, 1)} bps`
                : allProfitable
                  ? `> ${Math.max(...rows.map((row) => row.slippage_bps))} bps`
                  : "Not profitable"}
            </strong>
            <small>
              {breakEven != null
                ? `${pct(breakEven / 100, 3)} per fill. Your current setting is ${num(data.current_slippage_bps, 1)} bps.`
                : allProfitable
                  ? "Still profitable at every tested level."
                  : lowestBps === 0
                    ? `Unprofitable even at zero slippage, with the ${pct(data.taker_fee_percentage, 3)} taker fee and the spread alone.`
                    : `Unprofitable already at ${num(lowestBps, 1)} bps, the lowest tested level.`}
            </small>
          </div>

          {depletedRows.length > 0 && (
            <div className="sf-alert sf-alert--warning" role="note">
              <strong>
                Account used up in {depletedRows.length === rows.length ? "every run" : `${depletedRows.length} of ${rows.length} runs`}
              </strong>
              <span>
                Trading costs used up the starting capital. After that the remaining balance is too small for
                Kraken&apos;s minimum order, so no new trades are opened and the result stays the same. That is why
                these runs end with almost the same return; higher slippage only uses the account up sooner
                (fewer trades). See the Costs section above for the cost per trade.
              </span>
            </div>
          )}

          <div className="sf-table-wrap">
            <table className="sf-table slip-sensitivity__table">
              <thead>
                <tr>
                  <th>Slippage</th>
                  <th>Return</th>
                  <th className="slip-sensitivity__bar-col" aria-label="Return relative to zero" />
                  <th>Net profit</th>
                  <th>Max drawdown</th>
                  <th>Sharpe</th>
                  <th>Trades</th>
                  <th>Fees</th>
                  <th>Slippage cost</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const ret = Number(row.total_return_percentage);
                  const tone = ret > 0 ? "sf-value--positive" : ret < 0 ? "sf-value--negative" : "";
                  return (
                    <tr key={row.slippage_bps} className={row.is_current_setting ? "slip-sensitivity__current" : ""}>
                      <td className="sf-table__primary">
                        {num(row.slippage_bps, 1)} bps
                        <small> ({pct(row.slippage_percentage, 3)})</small>
                        {row.is_current_setting && <span className="sf-pill slip-sensitivity__tag">current</span>}
                      </td>
                      <td className={tone}>
                        {pct(ret)}
                        {row.depleted_at && <small className="slip-sensitivity__depleted">used up {shortDate(row.depleted_at)}</small>}
                      </td>
                      <td className="slip-sensitivity__bar-col">
                        <ReturnBar value={ret} maxAbs={maxAbs} />
                      </td>
                      <td className={tone}>{money(row.total_return, currency)}</td>
                      <td>{pct(row.max_drawdown_percentage)}</td>
                      <td>{num(row.sharpe_ratio)}</td>
                      <td>{row.number_of_trades ?? "—"}</td>
                      <td>{money(row.total_fees, currency)}</td>
                      <td>{money(row.total_slippage_cost, currency)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
