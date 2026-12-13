import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

import PortfolioOverview from "./components/PortfolioOverview";
import SessionList from "./components/sessions/SessionList";
import SessionDetail from "./components/sessions/SessionDetail";
import NewSessionWizard from "./components/sessions/NewSessionWizard";
import useTradingSessions from "./hooks/useTradingSessions";

import "./css/trading-sessions.css";

const STEPS = [
  { n: "01", tone: "indigo", title: "Choose a strategy", text: "Any saved strategy from your workspace" },
  { n: "02", tone: "teal", title: "Check assumptions", text: "Fee, slippage, spread and capital" },
  { n: "03", tone: "amber", title: "Start & monitor", text: "Evaluated at every candle close" },
  { n: "04", tone: "pink", title: "Manage sessions", text: "Pause to stop trading, stop to end session, or run again" },
];

export default function PaperTradePage({
  BASE_URL = "http://localhost:8001",
  onSelectTrade,
  onSelectPosition,
}) {
  const navigate = useNavigate();

  const {
    api,
    strategies,
    strategiesLoading,
    strategiesError,
    currencies,
    sessions,
    selectedSessionId,
    listTab,
    setListTab,
    details,
    loading,
    busy,
    error,
    refresh,
    selectSession,
    sessionAction,
    loadSettings,
    marketCandles,
    marketDataLoading,
    marketDataError,
    session,
    positions,
    trades,
    orders,
    performance,
    chartMarkers,
    portfolio,
    sessionName,
    market,
  } = useTradingSessions({ BASE_URL });

  const [wizardOpen, setWizardOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [wizardError, setWizardError] = useState("");
  const [confirmStop, setConfirmStop] = useState(false);

  const startSession = async (strategyId) => {
    if (!strategyId || starting) return;

    setStarting(true);
    setWizardError("");

    try {
      const created = await api(
        `/paper-trading/sessions/start?strategy_id=${encodeURIComponent(strategyId)}`,
        { method: "POST" }
      );
      const createdSession = created.session ?? created;

      if (!createdSession?.id) {
        throw new Error("The backend started the request but did not return a session ID.");
      }

      setWizardOpen(false);
      await refresh(createdSession.id);
    } catch (e) {
      setWizardError(e.message || "Could not start the paper-trading session.");
    } finally {
      setStarting(false);
    }
  };

  const openSettings = () => navigate("/settings");

  return (
    <main className="session-page">
      <header className="session-page__header">
        <div className="session-page__heading">
          <h1>Paper trading</h1>
          <p className="session-page__subtitle">
            Test saved strategies on live Kraken market data with virtual money. No real orders are sent.
            When a session convinces you, use <strong>Go live</strong> to run the strategy with real money in{" "}
            <button type="button" className="ts-link ts-link--inline" onClick={() => navigate("/live-trading")}>
              Automated Trading
            </button>
            .
          </p>
        </div>

        <div className="session-page__header-actions">
          <button
            type="button"
            className="sf-button sf-button--secondary"
            onClick={() => refresh()}
            disabled={loading}
          >
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          <button
            type="button"
            className="sf-button sf-button--primary"
            onClick={() => {
              setWizardError("");
              setWizardOpen(true);
            }}
          >
            New session +
          </button>
        </div>
      </header>

      <ol className="ts-steps" aria-label="How paper trading works">
        {STEPS.map((step) => (
          <li key={step.n} className={`sf-card ts-steps__item ts-tone--${step.tone}`}>
            <span className="ts-badge">{step.n}</span>
            <span>
              <strong>{step.title}</strong>
              <small>{step.text}</small>
            </span>
          </li>
        ))}
      </ol>

      {error && (
        <div className="sf-alert sf-alert--error" role="alert">
          {String(error)}
        </div>
      )}

      <PortfolioOverview portfolio={portfolio} />

      <div className="ts-layout">
        <SessionList
          sessions={sessions}
          strategies={strategies}
          currencies={currencies}
          selectedSessionId={selectedSessionId}
          tab={listTab}
          onTabChange={setListTab}
          onSelect={selectSession}
          onRunAgain={(id) => sessionAction("rerun", id)}
          onNewSession={() => setWizardOpen(true)}
          busy={busy}
        />

        {session ? (
          <SessionDetail
            key={session.id}
            session={session}
            name={sessionName}
            market={market}
            currencies={currencies}
            candles={marketCandles}
            chartLoading={marketDataLoading}
            chartError={marketDataError}
            chartMarkers={chartMarkers}
            performance={performance}
            positions={positions}
            trades={trades}
            orders={orders}
            activity={details?.activity ?? []}
            skippedOrders={details?.skipped_orders ?? []}
            busy={busy}
            onPause={() => sessionAction("pause")}
            onResume={() => sessionAction("resume")}
            onStop={() => setConfirmStop(true)}
            onRunAgain={() => sessionAction("rerun")}
            onGoLive={() => navigate(`/live-trading?from=${encodeURIComponent(session.id)}`)}
            onOpenSettings={openSettings}
            onSelectTrade={onSelectTrade}
            onSelectPosition={onSelectPosition}
          />
        ) : (
          <div className="sf-card ts-module ts-placeholder">
            <strong>{loading ? "Loading sessions…" : "No session selected"}</strong>
            <span>
              {loading
                ? "One moment."
                : "Start a new session, or pick one from the list to see its live results."}
            </span>
          </div>
        )}
      </div>

      {wizardOpen && (
        <NewSessionWizard
          strategies={strategies}
          strategiesLoading={strategiesLoading}
          strategiesError={strategiesError}
          currencies={currencies}
          loadSettings={loadSettings}
          starting={starting}
          error={wizardError}
          onStart={startSession}
          onClose={() => setWizardOpen(false)}
          onOpenSettings={openSettings}
          onCreateStrategy={() => navigate("/workspace/create")}
        />
      )}

      {confirmStop && session && (
        <div
          className="sf-modal-backdrop"
          role="presentation"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setConfirmStop(false);
          }}
        >
          <div className="sf-modal ts-stop" role="dialog" aria-modal="true" aria-labelledby="stop-title">
            <div className="sf-modal__icon sf-modal__icon--danger">!</div>

            <h2 id="stop-title">Stop this session?</h2>

            <p>
              Stopping closes all open positions at the current bid/ask and freezes the results.
              You can't resume a stopped session; use Run again to start a fresh one.
            </p>
            {session.status === "running" && (
              <p className="ts-stop__hint">Want to halt temporarily? Use Pause instead.</p>
            )}

            <div className="sf-modal__actions">
              <button type="button" className="sf-button sf-button--secondary" onClick={() => setConfirmStop(false)}>
                Cancel
              </button>

              {session.status === "running" && (
                <button
                  type="button"
                  className="sf-button ts-button--pink-outline"
                  onClick={async () => {
                    setConfirmStop(false);
                    await sessionAction("pause");
                  }}
                >
                  Pause instead
                </button>
              )}

              <button
                type="button"
                className="sf-button ts-button--pink"
                onClick={async () => {
                  setConfirmStop(false);
                  await sessionAction("stop");
                }}
              >
                Stop session
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
