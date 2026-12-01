import React from "react";

const definitions = [
  ["total_return_percentage", "Total return", "percent"],
  ["win_rate", "Win rate", "percent"],
  ["max_drawdown_percentage", "Max drawdown", "percent"],
  ["number_of_trades", "Closed trades", "number"],
  ["profit_factor", "Profit factor", "ratio"],
  ["sharpe_ratio", "Sharpe ratio", "ratio"],
];

function format(value, type, currency = "USD") {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  if (type === "percent") return `${n.toFixed(2)}%`;
  if (type === "ratio") return n.toFixed(2);
  if (type === "number") return new Intl.NumberFormat().format(n);
  return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(n);
}

/**
 * Displays only supplied session metrics. No backtest-only values (such as
 * buy-and-hold return or exit-reason breakdowns) are fabricated here.
 */
export default function PerformanceOverview({ performance = {} }) {
  const metrics = performance.metrics ?? performance;
  const currency = performance.currency ?? "USD";
  const available = definitions.filter(([key]) => metrics[key] !== undefined && metrics[key] !== null);

  return (
    <section className="paper-section">
      <div className="paper-section__heading">
        <div><h2>Performance</h2><p>Performance statistics calculated for this paper-trading session.</p></div>
        {performance.updated_at && <span className="sf-updated">Updated {new Date(performance.updated_at).toLocaleTimeString()}</span>}
      </div>
      {available.length ? (
        <div className={`sf-metric-grid ${available.length >= 6 ? "sf-metric-grid--six" : "sf-metric-grid--four"}`}>
          {available.map(([key, label, type]) => (
            <article className="sf-metric-card" key={key}>
              <span className="sf-metric-card__label">{label}</span>
              <strong>{format(metrics[key], type, currency)}</strong>
            </article>
          ))}
        </div>
      ) : (
        <div className="sf-empty sf-empty--compact">
          <strong>Performance metrics will appear here</strong>
          <span>Metrics become available when the session has generated performance data.</span>
        </div>
      )}
    </section>
  );
}
