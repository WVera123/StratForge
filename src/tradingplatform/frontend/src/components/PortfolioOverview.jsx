import React from "react";

const money = (value, currency = "USD") => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(n);
};

function Metric({ label, value, note, tone }) {
  return (
    <article className="sf-metric-card">
      <span className="sf-metric-card__label">{label}</span>
      <strong className={tone ? `sf-value--${tone}` : ""}>{value}</strong>
      {note && <small>{note}</small>}
    </article>
  );
}

export default function PortfolioOverview({ portfolio = {} }) {
  const currency = portfolio.currency ?? "USD";
  const realised = Number(portfolio.realised_pnl ?? portfolio.realized_pnl ?? 0);
  const unrealised = Number(portfolio.unrealised_pnl ?? portfolio.unrealized_pnl ?? 0);
  const equity = portfolio.equity ?? portfolio.current_equity;
  const initial = portfolio.initial_capital ?? portfolio.starting_capital;
  const available = portfolio.available_balance ?? portfolio.cash_balance ?? portfolio.balance;

  return (
    <section className="paper-section">
      <div className="paper-section__heading">
        <div><h2>Portfolio</h2><p>Current paper portfolio value and capital allocation.</p></div>
      </div>
      <div className="sf-metric-grid sf-metric-grid--four">
        <Metric label="Portfolio equity" value={money(equity, currency)} note={initial != null ? `Starting capital ${money(initial, currency)}` : "Current portfolio value"} />
        <Metric label="Available balance" value={money(available, currency)} note="Capital available for new positions" />
        <Metric label="Realised PnL" value={money(realised, currency)} tone={realised > 0 ? "positive" : realised < 0 ? "negative" : ""} note="Closed positions" />
        <Metric label="Unrealised PnL" value={money(unrealised, currency)} tone={unrealised > 0 ? "positive" : unrealised < 0 ? "negative" : ""} note="Open positions" />
      </div>
    </section>
  );
}
