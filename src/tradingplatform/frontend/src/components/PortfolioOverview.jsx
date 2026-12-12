import React from "react";
import InfoTip from "./InfoTip";
import { TIPS } from "./sessions/sessionUtils";

const money = (value, currency = "USD") => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(n);
};

function Metric({ label, value, note, tone, tip }) {
  return (
    <article className="sf-metric-card">
      <span className="sf-metric-card__label">{label}{tip && <> <InfoTip text={tip} /></>}</span>
      <strong className={tone ? `sf-value--${tone}` : ""}>{value}</strong>
      {note && <small>{note}</small>}
    </article>
  );
}

function MoneyMetrics({ totals }) {
  const currency = totals.currency ?? "USD";
  const realised = Number(totals.realised_pnl ?? totals.realized_pnl ?? 0);
  const unrealised = Number(totals.unrealised_pnl ?? totals.unrealized_pnl ?? 0);
  const equity = totals.equity ?? totals.current_equity;
  const initial = totals.initial_capital ?? totals.starting_capital;
  const available = totals.available_balance ?? totals.cash_balance ?? totals.balance;

  return (
    <div className="sf-metric-grid sf-metric-grid--four">
      <Metric label="Equity" tip={TIPS.equity} value={money(equity, currency)} note={initial != null ? `Started with ${money(initial, currency)}` : "Current portfolio value"} />
      <Metric label="Available cash" tip={TIPS.availableCash} value={money(available, currency)} note="Not invested in positions" />
      <Metric label="Realised PnL" tip={TIPS.realised} value={money(realised, currency)} tone={realised > 0 ? "positive" : realised < 0 ? "negative" : ""} note="From closed trades" />
      <Metric label="Unrealised PnL" tip={TIPS.unrealised} value={money(unrealised, currency)} tone={unrealised > 0 ? "positive" : unrealised < 0 ? "negative" : ""} note="Open positions, marked to market" />
    </div>
  );
}

// Totals of the active (running and paused) sessions only; stopped sessions
// keep their final result in History. Sessions in USD and in EUR are shown
// as separate totals, because their amounts cannot be added up.
export default function PortfolioOverview({ portfolio = {} }) {
  const active = Number(portfolio.active_sessions ?? 0);
  const groups = portfolio.by_currency ?? [];

  return (
    <section className="session-section">
      <div className="session-section__heading">
        <div>
          <h2>Active portfolio</h2>
          <p>
            {active === 1 ? "Combines 1 active session" : `Combines ${active} active sessions`} (running + paused).
            Stopped sessions keep their final result in History.
          </p>
        </div>
      </div>
      {groups.length > 1 ? (
        groups.map((group) => (
          <div key={group.currency}>
            <h3>
              {group.currency} ({group.active_sessions === 1 ? "1 session" : `${group.active_sessions} sessions`})
            </h3>
            <MoneyMetrics totals={group} />
          </div>
        ))
      ) : (
        <MoneyMetrics totals={portfolio} />
      )}
    </section>
  );
}
