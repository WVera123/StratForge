import React, {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useNavigate } from "react-router-dom";

import PortfolioOverview from "./components/PortfolioOverview";
import SessionList from "./components/paper/SessionList";
import SessionDetail from "./components/paper/SessionDetail";
import NewSessionWizard from "./components/paper/NewSessionWizard";
import {
  ACTIVE_STATUSES,
  asArray,
  getId,
  getStrategyName,
  instrumentName,
  marketName,
} from "./components/paper/paperUtils";

import "./css/paper-trading.css";

const REFRESH_INTERVAL = 60000;

const STEPS = [
  { n: "01", tone: "indigo", title: "Choose a strategy", text: "Any saved strategy from your workspace" },
  { n: "02", tone: "teal", title: "Check assumptions", text: "Fee, slippage, spread and capital" },
  { n: "03", tone: "amber", title: "Start & monitor", text: "Evaluated at every candle close" },
  { n: "04", tone: "pink", title: "Manage sessions", text: "Pause to stop trading, stop to end session, or run again" },
];

function toUnixSeconds(value) {
  if (value == null) return null;

  const numeric = Number(value);

  if (Number.isFinite(numeric)) {
    return Math.floor(numeric > 1e12 ? numeric / 1000 : numeric);
  }

  const parsed = new Date(value).getTime();

  return Number.isFinite(parsed) ? Math.floor(parsed / 1000) : null;
}

function getCandleClose(candle) {
  const close = Number(candle?.close ?? candle?.c ?? candle?.price);
  return Number.isFinite(close) && close > 0 ? close : null;
}

function calculateMetrics(session, trades = []) {
  const pnls = trades
    .map((t) => Number(t.net_pnl ?? t.pnl ?? t.realized_pnl ?? t.realised_pnl))
    .filter(Number.isFinite);

  const wins = pnls.filter((p) => p > 0);
  const losses = pnls.filter((p) => p < 0);
  const initial = Number(session?.initial_capital ?? 0);
  const equity = Number(session?.equity ?? session?.cash ?? initial);

  let peak = initial;
  let running = initial;
  let maxDrawdown = 0;

  pnls.forEach((pnl) => {
    running += pnl;
    peak = Math.max(peak, running);
    if (peak > 0) {
      maxDrawdown = Math.max(maxDrawdown, ((peak - running) / peak) * 100);
    }
  });

  const grossWins = wins.reduce((sum, p) => sum + p, 0);
  const grossLosses = Math.abs(losses.reduce((sum, p) => sum + p, 0));

  return {
    total_return_percentage: initial > 0 ? ((equity - initial) / initial) * 100 : null,
    win_rate: pnls.length ? (wins.length / pnls.length) * 100 : null,
    max_drawdown_percentage: pnls.length ? maxDrawdown : null,
    number_of_trades: pnls.length,
    profit_factor: grossLosses > 0 ? grossWins / grossLosses : grossWins > 0 ? null : 0,
    sharpe_ratio: null,
    net_realized_pnl: pnls.reduce((sum, p) => sum + p, 0),
  };
}

// Totals over active (running and paused) sessions only. A stopped session keeps
// its frozen result in History but no longer counts towards the portfolio.
function aggregatePortfolio(sessions = []) {
  const active = sessions.filter((s) => ACTIVE_STATUSES.includes(String(s.status)));

  const aggregate = active.reduce(
    (acc, session) => {
      acc.initial_capital += Number(session.initial_capital ?? 0);
      acc.cash += Number(session.cash ?? 0);
      acc.equity += Number(session.equity ?? session.cash ?? 0);
      acc.realized_pnl += Number(session.realized_pnl ?? session.realised_pnl ?? 0);
      acc.unrealized_pnl += Number(session.unrealized_pnl ?? session.unrealised_pnl ?? 0);
      return acc;
    },
    {
      initial_capital: 0,
      cash: 0,
      equity: 0,
      realized_pnl: 0,
      unrealized_pnl: 0,
      currency: "USD",
    }
  );

  aggregate.active_sessions = active.length;
  aggregate.total_return_percentage =
    aggregate.initial_capital > 0
      ? ((aggregate.equity - aggregate.initial_capital) / aggregate.initial_capital) * 100
      : 0;
  aggregate.available_balance = aggregate.cash;

  return aggregate;
}

function readUserId(explicitUserId) {
  if (explicitUserId != null && explicitUserId !== "") {
    return explicitUserId;
  }

  try {
    return (
      localStorage.getItem("user-id") ||
      localStorage.getItem("user_id") ||
      localStorage.getItem("userId") ||
      ""
    );
  } catch {
    return "";
  }
}

const tabFor = (session) =>
  session && !ACTIVE_STATUSES.includes(String(session.status)) ? "history" : "active";

export default function PaperTradePage({
  BASE_URL = "http://localhost:8001",
  userId,
  onSelectTrade,
  onSelectPosition,
}) {
  const navigate = useNavigate();

  const [strategies, setStrategies] = useState([]);
  const [strategiesLoading, setStrategiesLoading] = useState(true);
  const [strategiesError, setStrategiesError] = useState("");
  const [currencies, setCurrencies] = useState([]);

  const [sessions, setSessions] = useState([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [listTab, setListTab] = useState("active");
  const [details, setDetails] = useState(null);

  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const [wizardOpen, setWizardOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [wizardError, setWizardError] = useState("");
  const [confirmStop, setConfirmStop] = useState(false);

  const [marketCandles, setMarketCandles] = useState([]);
  const [marketDataLoading, setMarketDataLoading] = useState(false);
  const [marketDataError, setMarketDataError] = useState("");

  const portfolio = useMemo(() => aggregatePortfolio(sessions), [sessions]);

  useEffect(() => {
    let cancelled = false;

    const fetchStrategies = async () => {
      setStrategiesLoading(true);
      setStrategiesError("");

      try {
        const id = readUserId(userId);
        const response = await fetch(
          `${BASE_URL}/strategies/get`,
          id ? { headers: { "user-id": String(id) } } : undefined
        );
        const body = await response.json().catch(() => []);

        if (!response.ok) {
          throw new Error(body.detail || body.message || `Failed to load strategies (${response.status})`);
        }

        if (!cancelled) setStrategies(asArray(body));
      } catch (e) {
        if (!cancelled) {
          setStrategies([]);
          setStrategiesError(e.message || "Unable to load saved strategies.");
        }
      } finally {
        if (!cancelled) setStrategiesLoading(false);
      }
    };

    fetchStrategies();

    return () => {
      cancelled = true;
    };
  }, [BASE_URL, userId]);

  useEffect(() => {
    let cancelled = false;

    fetch(`${BASE_URL}/currencies`)
      .then((response) => {
        if (!response.ok) throw new Error(`Failed to load currencies (${response.status})`);
        return response.json();
      })
      .then((data) => {
        if (!cancelled) setCurrencies(asArray(data));
      })
      .catch((e) => {
        console.error("Could not load currencies:", e);
        if (!cancelled) setCurrencies([]);
      });

    return () => {
      cancelled = true;
    };
  }, [BASE_URL]);

  const api = useCallback(
    async (path, options = {}) => {
      const id = readUserId(userId);

      if (!id) {
        throw new Error(
          "User ID is missing. Pass the authenticated user ID to PaperTradePage or store it as 'user-id'."
        );
      }

      const response = await fetch(`${BASE_URL}${path}`, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          "user-id": String(id),
          ...(options.headers || {}),
        },
      });

      const body = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(body.detail || body.message || `Request failed (${response.status})`);
      }

      return body;
    },
    [BASE_URL, userId]
  );

  // Current global settings, shown read-only in the wizard.
  const loadSettings = useCallback(async () => {
    const id = readUserId(userId);
    const query = id ? `?user_id=${encodeURIComponent(id)}` : "";
    const response = await fetch(`${BASE_URL}/settings${query}`);

    if (!response.ok) {
      throw new Error(`Could not load your settings (${response.status}).`);
    }

    return response.json();
  }, [BASE_URL, userId]);

  const refresh = useCallback(
    async (preferredSessionId = selectedSessionId) => {
      setLoading(true);
      setError("");

      try {
        const nextSessions = asArray(await api("/paper-trading/sessions/get"));
        setSessions(nextSessions);

        const target =
          nextSessions.find((s) => String(s.id) === String(preferredSessionId)) ??
          nextSessions.find((s) => s.status === "running") ??
          nextSessions.find((s) => s.status === "paused") ??
          nextSessions[0] ??
          null;

        setSelectedSessionId(target ? String(target.id) : "");
        setListTab(tabFor(target));

        setDetails(target ? await api(`/paper-trading/sessions/get_details/${target.id}`) : null);
      } catch (e) {
        setError(e.message || "Unable to load paper-trading data.");
      } finally {
        setLoading(false);
      }
    },
    [api, selectedSessionId]
  );

  // Initial load only.
  useEffect(() => {
    refresh("");
  }, []);

  const selectSession = async (id) => {
    setSelectedSessionId(String(id));
    setError("");

    try {
      setDetails(await api(`/paper-trading/sessions/get_details/${id}`));
    } catch (e) {
      setError(e.message || "Unable to load this session.");
    }
  };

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

  const session = details?.session ?? null;

  const sessionAction = async (action, sessionId = session?.id) => {
    if (!sessionId) return;

    setBusy(true);
    setError("");

    try {
      const result = await api(`/paper-trading/sessions/${sessionId}/${action}`, { method: "POST" });
      // Run again returns the new session; select it.
      await refresh(action === "rerun" ? result?.id ?? sessionId : sessionId);
    } catch (e) {
      setError(e.message || `Unable to ${action} the session.`);
    } finally {
      setBusy(false);
    }
  };

  // Closed positions stay in the table as 'flat' rows with quantity 0.
  const positions = useMemo(
    () =>
      (details?.positions ?? [])
        .filter(
          (position) =>
            Math.abs(Number(position.quantity ?? 0)) > 0 &&
            String(position.side ?? "").toLowerCase() !== "flat"
        )
        .map((position) => ({
          ...position,
          symbol: position.symbol ?? position.instrument_symbol ?? instrumentName(position.instrument_id, currencies),
        })),
    [details, currencies]
  );

  const trades = details?.trades ?? [];
  const orders = details?.orders ?? [];

  const paperBenchmark = useMemo(() => {
    const initialCapital = Number(session?.initial_capital ?? 0);
    const empty = { returnPct: null, returnAbs: null, data: [] };

    if (initialCapital <= 0 || marketCandles.length === 0) return empty;

    const sessionStart = toUnixSeconds(session?.created_at ?? session?.started_at);

    const candles = marketCandles
      .map((candle) => {
        const timestamp = candle.timestamp ?? candle.time ?? candle.open_time ?? candle.datetime;
        return { time: toUnixSeconds(timestamp), close: getCandleClose(candle) };
      })
      .filter(
        (candle) =>
          candle.time !== null &&
          candle.close !== null &&
          (sessionStart === null || candle.time >= sessionStart)
      )
      .sort((a, b) => a.time - b.time);

    if (candles.length === 0) return empty;

    const firstPrice = candles[0].close;
    const finalValue = initialCapital * (candles[candles.length - 1].close / firstPrice);
    const returnAbs = finalValue - initialCapital;

    return {
      returnPct: (returnAbs / initialCapital) * 100,
      returnAbs,
      data: candles.map((candle) => ({
        timestamp: new Date(candle.time * 1000).toISOString(),
        price: candle.close,
      })),
    };
  }, [session, marketCandles]);

  const initialCapital = Number(session?.initial_capital ?? 0);
  const currentEquity = Number(session?.equity ?? session?.cash ?? initialCapital);
  const totalReturnAbs = initialCapital > 0 ? currentEquity - initialCapital : null;

  const performance = {
    metrics: {
      ...(details?.performance?.metrics ?? details?.performance ?? calculateMetrics(session, trades)),
      total_return_abs: totalReturnAbs,
      total_net_profit: totalReturnAbs,
      currency: details?.performance?.currency ?? "USD",
    },
    equity_curve: details?.equity_curve ?? [],
    trades,
    currency: details?.performance?.currency ?? "USD",
    updated_at: details?.analytics_updated_at ?? null,
    benchmark: paperBenchmark,
  };

  const chartMarkers = useMemo(() => {
    const markers = [];

    const toMarkerTime = (value) => {
      if (!value) return null;
      const milliseconds = new Date(value).getTime();
      return Number.isFinite(milliseconds) ? Math.floor(milliseconds / 1000) : null;
    };

    const addEntryMarker = (side, timestamp) => {
      const time = toMarkerTime(timestamp);
      if (time === null) return;

      const isLong = String(side).toLowerCase() === "long";

      markers.push({
        time,
        position: isLong ? "belowBar" : "aboveBar",
        color: isLong ? "#16a34a" : "#dc2626",
        shape: isLong ? "arrowUp" : "arrowDown",
        text: isLong ? "Long" : "Short",
      });
    };

    const addExitMarker = (timestamp) => {
      const time = toMarkerTime(timestamp);
      if (time === null) return;

      markers.push({
        time,
        position: "aboveBar",
        color: "#6b7280",
        shape: "circle",
        text: "Exit",
      });
    };

    // Closed trades contain both entry and exit timestamps.
    trades.forEach((trade) => {
      addEntryMarker(trade.side, trade.entry_timestamp);
      if (trade.exit_timestamp) addExitMarker(trade.exit_timestamp);
    });

    positions.forEach((position) => {
      const timestamp = toMarkerTime(position.entry_timestamp);
      if (timestamp === null) return;

      const label = String(position.side).toLowerCase() === "short" ? "Short" : "Long";
      const alreadyAdded = markers.some((marker) => marker.time === timestamp && marker.text === label);

      if (!alreadyAdded) addEntryMarker(position.side, position.entry_timestamp);
    });

    return markers.sort((a, b) => a.time - b.time);
  }, [trades, positions]);

  const strategyForSession =
    strategies.find((s) => String(getId(s)) === String(session?.strategy_id)) ?? null;

  const sessionName = session
    ? `${session.strategy_name ?? (strategyForSession ? getStrategyName(strategyForSession) : "Paper session")} #${session.id}`
    : "";

  const market = session ? marketName(session, currencies) : "—";

  // Chart data and analytics refresh on a fixed cadence while a session is shown.
  useEffect(() => {
    let cancelled = false;
    let timeoutId = null;

    const fetchMarketData = async () => {
      try {
        setMarketDataLoading(true);
        setMarketDataError("");

        const response = await api(`/paper-trading/sessions/${encodeURIComponent(session.id)}/chart`);
        if (cancelled) return;

        const chartData = Array.isArray(response?.data) ? response.data : [];
        setMarketCandles(chartData);
        setMarketDataError(chartData.length === 0 ? "No chart data is available for this session yet." : "");

        // Refresh the session's analytics and the portfolio on the same cadence.
        try {
          const [detailResponse, sessionResponse] = await Promise.all([
            api(`/paper-trading/sessions/get_details/${encodeURIComponent(session.id)}`),
            api("/paper-trading/sessions/get"),
          ]);

          if (!cancelled) {
            setDetails(detailResponse);
            setSessions(asArray(sessionResponse));
          }
        } catch (detailError) {
          console.warn("Could not refresh paper-trading performance:", detailError);
        }
      } catch (e) {
        console.error("Paper-trading chart data error:", e);
        if (!cancelled) setMarketDataError(e?.message || "Unable to load paper-trading chart data.");
      } finally {
        if (!cancelled) {
          setMarketDataLoading(false);
          // Schedule the next request only after this request finishes.
          timeoutId = setTimeout(fetchMarketData, REFRESH_INTERVAL);
        }
      }
    };

    setMarketCandles([]);
    setMarketDataError("");

    if (session?.id) {
      fetchMarketData();
    } else {
      setMarketDataLoading(false);
    }

    return () => {
      cancelled = true;
      if (timeoutId) clearTimeout(timeoutId);
    };
  }, [api, session?.id]);

  const openSettings = () => navigate("/settings");

  return (
    <main className="paper-page">
      <header className="paper-page__header">
        <div className="paper-page__heading">
          <h1>Paper trading</h1>
          <p className="paper-page__subtitle">
            Test saved strategies on live Kraken market data with virtual money. No real orders are sent.
          </p>
        </div>

        <div className="paper-page__header-actions">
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

      <ol className="pt-steps" aria-label="How paper trading works">
        {STEPS.map((step) => (
          <li key={step.n} className={`sf-card pt-steps__item pt-tone--${step.tone}`}>
            <span className="pt-badge">{step.n}</span>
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

      <div className="pt-layout">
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
            busy={busy}
            onPause={() => sessionAction("pause")}
            onResume={() => sessionAction("resume")}
            onStop={() => setConfirmStop(true)}
            onRunAgain={() => sessionAction("rerun")}
            onOpenSettings={openSettings}
            onSelectTrade={onSelectTrade}
            onSelectPosition={onSelectPosition}
          />
        ) : (
          <div className="sf-card pt-module pt-placeholder">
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
          <div className="sf-modal pt-stop" role="dialog" aria-modal="true" aria-labelledby="stop-title">
            <div className="sf-modal__icon sf-modal__icon--danger">!</div>

            <h2 id="stop-title">Stop this session?</h2>

            <p>
              Stopping closes all open positions at the current bid/ask and freezes the results.
              You can't resume a stopped session; use Run again to start a fresh one.
            </p>
            {session.status === "running" && (
              <p className="pt-stop__hint">Want to halt temporarily? Use Pause instead.</p>
            )}

            <div className="sf-modal__actions">
              <button type="button" className="sf-button sf-button--secondary" onClick={() => setConfirmStop(false)}>
                Cancel
              </button>

              {session.status === "running" && (
                <button
                  type="button"
                  className="sf-button pt-button--pink-outline"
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
                className="sf-button pt-button--pink"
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
