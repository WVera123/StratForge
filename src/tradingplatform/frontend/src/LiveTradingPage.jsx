import { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import PortfolioOverview from "./components/PortfolioOverview";
import SessionList from "./components/sessions/SessionList";
import SessionDetail from "./components/sessions/SessionDetail";
import StepUpModal from "./components/StepUpModal";
import LiveSessionWizard from "./components/live/LiveSessionWizard";
import { LinkKrakenAccount, LinkedAccount } from "./components/live/LinkKrakenAccount";
import { EmergencyBanner, EmergencyStopButton, KrakenSelfHelp } from "./components/live/EmergencyStop";
import { LIVE_ACTIVE_STATUSES } from "./components/sessions/sessionUtils";
import useTradingSessions from "./hooks/useTradingSessions";
import useStepUp from "./hooks/useStepUp";

import "./css/trading-sessions.css";
import "./css/live-trading.css";

const STATUS_POLL_MS = 30000;

const LIVE_ENDPOINTS = {
  list: "/live-trading/sessions",
  details: (id) => `/live-trading/sessions/${encodeURIComponent(id)}`,
  chart: (id) => `/live-trading/sessions/${encodeURIComponent(id)}/chart`,
  action: (id, action) => `/live-trading/sessions/${encodeURIComponent(id)}/${action}`,
};

const STEPS = [
  { n: "01", tone: "indigo", title: "Link Kraken", text: "A key without withdrawal rights" },
  { n: "02", tone: "teal", title: "Go live", text: "From Paper Trading or a strategy" },
  { n: "03", tone: "amber", title: "Confirm", text: "Costs, limits and checklist, with 2FA" },
  { n: "04", tone: "pink", title: "Monitor", text: "Pauses on problems; emergency stop anytime" },
];

// Automated Trading (research document 8.5 and 8.7): the same strategies and
// session views as Paper Trading, with real orders on the user's own Kraken
// account. Orders are only sent by the worker on the server (ATN-05).
export default function LiveTradingPage({
  BASE_URL = "http://localhost:8001",
  onSelectTrade,
  onSelectPosition,
}) {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const {
    api,
    strategies,
    strategiesLoading,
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
  } = useTradingSessions({
    BASE_URL,
    endpoints: LIVE_ENDPOINTS,
    activeStatuses: LIVE_ACTIVE_STATUSES,
    fallbackName: "Live session",
  });

  const { withStepUp, stepUp } = useStepUp();

  const [account, setAccount] = useState(null);
  const [worker, setWorker] = useState(null);
  const [emergency, setEmergency] = useState(null);
  const [statusError, setStatusError] = useState("");

  const [wizardOpen, setWizardOpen] = useState(false);
  const [paperSession, setPaperSession] = useState(null);
  const [confirmStop, setConfirmStop] = useState(false);

  const loadStatus = useCallback(async () => {
    try {
      const [accountStatus, workerStatus, emergencyStatus] = await Promise.all([
        api("/live-trading/account"),
        api("/live-trading/worker"),
        api("/live-trading/emergency-stop"),
      ]);
      setAccount(accountStatus);
      setWorker(workerStatus);
      setEmergency(emergencyStatus);
      setStatusError("");
    } catch (e) {
      setStatusError(e.message || "Could not load the status of Automated Trading.");
    }
  }, [api]);

  useEffect(() => {
    const first = setTimeout(loadStatus, 0);
    const id = setInterval(loadStatus, STATUS_POLL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(id);
    };
  }, [loadStatus]);

  // Go live from Paper Trading: /live-trading?from=<paper session id> (8.7).
  const fromPaper = searchParams.get("from");
  useEffect(() => {
    if (!fromPaper) return;
    let cancelled = false;

    api(`/paper-trading/sessions/get_details/${encodeURIComponent(fromPaper)}`)
      .then((result) => {
        if (cancelled) return;
        setPaperSession(result.session);
        setWizardOpen(true);
      })
      .catch(() => {
        if (!cancelled) setStatusError("The paper session to go live from was not found.");
      });

    return () => {
      cancelled = true;
    };
  }, [api, fromPaper]);

  const closeWizard = () => {
    setWizardOpen(false);
    setPaperSession(null);
    if (fromPaper) setSearchParams({}, { replace: true });
  };

  const afterEmergencyChange = async () => {
    await loadStatus();
    await refresh();
  };

  const linked = account?.linked === true;
  const hasActive = sessions.some((s) => LIVE_ACTIVE_STATUSES.includes(String(s.status)));
  const workerAlive = worker?.alive === true;
  const emergencyActive = emergency?.active === true;

  return (
    <main className="session-page live-page">
      <header className="session-page__header">
        <div className="session-page__heading">
          <h1>
            Automated Trading <span className="ts-live-badge">Real money</span>
          </h1>
          <p className="session-page__subtitle">
            Run your strategies with real orders on your own Kraken account. Same strategy code as your backtests
            and Paper Trading.
          </p>
          {linked && (
            <LinkedAccount account={account} api={api} onUnlinked={loadStatus} />
          )}
        </div>

        <div className="session-page__header-actions">
          <button type="button" className="sf-button sf-button--secondary" onClick={() => refresh()} disabled={loading}>
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          {(hasActive || emergencyActive) && (
            <EmergencyStopButton api={api} workerAlive={workerAlive} onDone={afterEmergencyChange} />
          )}
          {linked && (
            <button
              type="button"
              className="sf-button sf-button--primary"
              onClick={() => setWizardOpen(true)}
              disabled={emergencyActive}
            >
              New live session +
            </button>
          )}
        </div>
      </header>

      {emergencyActive && (
        <EmergencyBanner
          emergency={emergency}
          api={api}
          withStepUp={withStepUp}
          onCleared={afterEmergencyChange}
        />
      )}

      {worker && !workerAlive && hasActive && (
        <div className="lt-banner lt-banner--emergency" role="alert">
          <div>
            <strong>The live trading worker is not running.</strong>
            <span>
              Open positions are not followed and no orders are placed
              {worker.last_seen ? " since the last heartbeat" : ""}. If needed, act on Kraken yourself:
            </span>
            <KrakenSelfHelp />
          </div>
        </div>
      )}

      {worker && !workerAlive && !hasActive && linked && (
        <div className="lt-banner lt-banner--info">
          <div>
            <strong>The live trading worker is not running.</strong>
            <span>
              Only the worker can reach Kraken with your key, so a live session can't be prepared or started until
              it runs. Start it with <code>python run_live_trading.py</code> in the backend folder.
            </span>
          </div>
        </div>
      )}

      {worker && workerAlive && worker.version_match === false && (
        <div className="lt-banner lt-banner--emergency" role="alert">
          <div>
            <strong>The API and the live trading worker run different versions.</strong>
            <span>
              No live session can be started or resumed until both run the same code. Deploy the same version to
              the server and restart the API and the worker (API {worker.api_version || "unknown"}, worker{" "}
              {worker.version || "unknown"}).
            </span>
          </div>
        </div>
      )}

      {worker && workerAlive && worker.live_trading_enabled === false && (
        <div className="lt-banner lt-banner--info">
          <div>
            <strong>Real orders are switched off on this server.</strong>
            <span>
              Sessions run and the Risk Manager checks every order, but no order is sent to Kraken
              (LIVE_TRADING_ENABLED is off). The order is refused and the session pauses.
            </span>
          </div>
        </div>
      )}

      {(error || statusError) && (
        <div className="sf-alert sf-alert--error" role="alert">
          {String(error || statusError)}
        </div>
      )}

      {account && !linked && (
        <>
          <ol className="ts-steps" aria-label="How Automated Trading works">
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
          <LinkKrakenAccount api={api} withStepUp={withStepUp} onLinked={setAccount} />
        </>
      )}

      {(linked || sessions.length > 0) && (
        <>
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
              onRunAgain={() => {}}
              onNewSession={() => setWizardOpen(true)}
              busy={busy}
              activeStatuses={LIVE_ACTIVE_STATUSES}
              fallbackName="Live session"
              ariaLabel="Live trading sessions"
              live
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
                shadow={details?.shadow ?? null}
                busy={busy}
                onPause={() => sessionAction("pause")}
                onResume={() => sessionAction("resume", session.id, withStepUp)}
                onStop={() => setConfirmStop(true)}
                onOpenSettings={() => navigate("/settings")}
                onSelectTrade={onSelectTrade}
                onSelectPosition={onSelectPosition}
                live
              />
            ) : (
              <div className="sf-card ts-module ts-placeholder">
                <strong>{loading ? "Loading sessions…" : "No live session selected"}</strong>
                <span>
                  {loading
                    ? "One moment."
                    : "Start a new live session, or use Go live on a Paper Trading session."}
                </span>
              </div>
            )}
          </div>
        </>
      )}

      {wizardOpen && (
        <LiveSessionWizard
          api={api}
          withStepUp={withStepUp}
          strategies={strategies}
          strategiesLoading={strategiesLoading}
          currencies={currencies}
          paperSession={paperSession}
          onStarted={async (created) => {
            closeWizard();
            await refresh(created?.id);
          }}
          onClose={closeWizard}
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

            <h2 id="stop-title">Stop this live session?</h2>

            <p>
              The session's own position is closed on Kraken with a real market order (a long is sold, a short is
              bought back), then the session stops. Coins and positions you hold yourself are not touched. A stopped
              session can't be resumed.
            </p>
            {session.status === "running" && (
              <p className="ts-stop__hint">Want to halt without selling? Use Pause instead.</p>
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
                Sell and stop
              </button>
            </div>
          </div>
        </div>
      )}

      <StepUpModal {...stepUp} action="confirm this action" />
    </main>
  );
}
