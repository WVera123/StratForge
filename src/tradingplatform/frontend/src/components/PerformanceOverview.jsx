
import React, { useMemo, useState } from "react";
import BacktestMetrics from "./BacktestMetrics";
import EquityCurve from "./charts/EquityCurve";
import InfoTip from "./InfoTip";
import { TIPS } from "./sessions/sessionUtils";
import "../css/cost-breakdown.css";

export default function PerformanceOverview({ performance = {}, initialCapital }) {
  const [activeTab, setActiveTab] = useState("overview");

  const metrics =
    performance?.metrics ??
    performance?.performance?.metrics ??
    performance?.performance ??
    performance ??
    {};

  const equityCurve = useMemo(
    () =>
      performance?.equity_curve ??
      performance?.equityCurve ??
      performance?.data?.equity_curve ??
      [],
    [performance]
  );

  const benchmark = performance?.benchmark ?? {};

  const currency = metrics.currency ?? performance.currency ?? "USD";

  const netProfit =
    metrics.total_return_abs ??
    metrics.total_net_profit ??
    null;

  const money = (value) =>
    new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(Number(value));

  const lastPoint = equityCurve.length ? equityCurve[equityCurve.length - 1] : null;
  const openUnrealised = Number(metrics.net_unrealized_pnl ?? lastPoint?.unrealized_pnl);
  const netNote =
    lastPoint?.has_open_position && Number.isFinite(openUnrealised)
      ? `of which ${money(openUnrealised)} unrealised (open positions)`
      : null;

  const cards = [
    {
      key: "net",
      note: netNote,
      label: "Total net profit",
      tip: TIPS.netProfit,
      value:
        netProfit == null
          ? "—"
          : new Intl.NumberFormat(undefined, {
            style: "currency",
            currency,
            maximumFractionDigits: 2,
          }).format(Number(netProfit)),
      positive: Number(netProfit) > 0,
      negative: Number(netProfit) < 0,
    },
    {
      key: "drawdown",
      label: "Max drawdown",
      tip: TIPS.maxDrawdown,
      value:
        metrics.max_drawdown_percentage == null
          ? "—"
          : `${Number(metrics.max_drawdown_percentage).toFixed(2)}%`,
    },
    {
      key: "factor",
      label: "Profit factor",
      tip: TIPS.profitFactor,
      value:
        metrics.profit_factor == null
          ? "—"
          : Number(metrics.profit_factor).toFixed(2),
    },
    {
      key: "sharpe",
      label: "Sharpe ratio",
      tip: TIPS.sharpe,
      value:
        metrics.sharpe_ratio == null
          ? "—"
          : Number(metrics.sharpe_ratio).toFixed(2),
    },
  ];

  return (
    <section className="session-section session-performance">
      <div className="session-section__heading">
        <div>
          <h2>Performance</h2>
          <p>
            From the session start until now, or until it was stopped.
          </p>
        </div>

        {performance.updated_at && (
          <span className="sf-updated">
            Updated{" "}
            {new Date(performance.updated_at).toLocaleTimeString()}
          </span>
        )}
      </div>

      <div
        className="sf-tabs session-performance__tabs"
        role="tablist"
        aria-label="Performance views"
      >
        <button
          type="button"
          className={activeTab === "overview" ? "is-active" : ""}
          onClick={() => setActiveTab("overview")}
          role="tab"
          aria-selected={activeTab === "overview"}
        >
          Overview
        </button>

        <button
          type="button"
          className={activeTab === "metrics" ? "is-active" : ""}
          onClick={() => setActiveTab("metrics")}
          role="tab"
          aria-selected={activeTab === "metrics"}
        >
          Metrics
        </button>
      </div>

      {activeTab === "overview" ? (
        <>
          {metrics.cost_summary?.warning && (
            <div className="cost-breakdown__warning" role="alert">
              <span className="cost-breakdown__warning-icon" aria-hidden="true">!</span>
              <div>
                <strong>Costs eat most of the return</strong>
                <span>
                  The gross return per trade is below {metrics.cost_summary.warning_multiple ?? 2}× the round-trip costs.
                  See Metrics for the cost breakdown.
                </span>
              </div>
            </div>
          )}
          <div className="sf-metric-grid sf-metric-grid--four">
            {cards.map((card) => (
              <article
                className="sf-metric-card"
                key={card.key}
              >
                <span className="sf-metric-card__label">
                  {card.label} <InfoTip text={card.tip} />
                </span>

                <strong
                  className={"sf--value"}
                >
                  {card.value}
                </strong>
                {card.note && <small>{card.note}</small>}
              </article>
            ))}
          </div>

          {equityCurve.length > 0 ? (
            <EquityCurve
              data={equityCurve}
              benchmarkData={benchmark.data ?? []}
              initialCapital={Number(
                initialCapital ??
                metrics.initial_capital ??
                performance.initial_capital ??
                equityCurve[0]?.equity ??
                10000
              )}
              showBenchmark
              lineColor="#A57329"
              seriesLabel="Paper equity"
              drawdownLabel="Drawdown"
            />
          ) : (
            <div className="sf-empty sf-empty--compact">
              <strong>
                Equity curve is not available yet
              </strong>
              <span>
                Historical equity appears once market candles
                are available for this session.
              </span>
            </div>
          )}
        </>
      ) : (
        <BacktestMetrics
          metrics={metrics}
          trades={performance.trades ?? []}
          bnhReturnPct={benchmark.returnPct}
          bnhReturnAbs={benchmark.returnAbs}
          showBenchmark
          isTradingSession
        />
      )}
      <p className="ts-disclaimer">
        Simulation: assumes your orders don't move the price and always fill in full.
        Real results may be different.
      </p>
    </section>
  );
}
