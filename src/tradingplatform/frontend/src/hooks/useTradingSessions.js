import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  ACTIVE_STATUSES,
  asArray,
  getId,
  getStrategyName,
  instrumentName,
  marketName,
  quoteCurrency,
} from "../components/sessions/sessionUtils";
import { apiFetch } from "../helpers/auth";
import { gainTextColor, lossColor } from "../helpers/pnlColors";

// Shared page logic of Paper Trading and Automated Trading: sessions, the
// selected session with its details and chart, polling and session actions.
// The pages differ in their endpoints and in which statuses count as active.

const REFRESH_INTERVAL = 60000;

export const PAPER_ENDPOINTS = {
  list: "/paper-trading/sessions/get",
  details: (id) => `/paper-trading/sessions/get_details/${encodeURIComponent(id)}`,
  chart: (id) => `/paper-trading/sessions/${encodeURIComponent(id)}/chart`,
  action: (id, action) => `/paper-trading/sessions/${encodeURIComponent(id)}/${action}`,
};

// The backend answers with a string, a validation list or an object with a
// code and a message. The error keeps the status and code, so a caller can
// react to step_up_required (2FA) or a refused live session.
export async function apiError(response) {
  const body = await response.json().catch(() => ({}));
  const detail = body.detail ?? body.message;
  let message;

  if (Array.isArray(detail)) {
    message = detail.map((item) => item.msg).join(" ");
  } else if (detail && typeof detail === "object") {
    message = detail.message || detail.error || `Request failed (${response.status})`;
  } else {
    message = detail || `Request failed (${response.status})`;
  }

  const error = new Error(message);
  error.status = response.status;
  error.detail = detail;
  error.code = typeof detail === "string" ? detail : detail?.code;
  return error;
}

export function useApi(BASE_URL) {
  return useCallback(
    async (path, options = {}) => {
      const response = await apiFetch(`${BASE_URL}${path}`, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(options.headers || {}),
        },
      });

      if (!response.ok) {
        throw await apiError(response);
      }

      return response.status === 204 ? null : response.json().catch(() => ({}));
    },
    [BASE_URL]
  );
}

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
    profit_factor: !pnls.length ? null : grossLosses > 0 ? grossWins / grossLosses : grossWins > 0 ? null : 0,
    sharpe_ratio: null,
    net_realized_pnl: pnls.reduce((sum, p) => sum + p, 0),
  };
}

function sumSessions(sessions, currency) {
  const totals = sessions.reduce(
    (acc, session) => {
      acc.initial_capital += Number(session.initial_capital ?? 0);
      acc.cash += Number(session.cash ?? 0);
      acc.equity += Number(session.equity ?? session.cash ?? 0);
      acc.realized_pnl += Number(session.realized_pnl ?? session.realised_pnl ?? 0);
      acc.unrealized_pnl += Number(session.unrealized_pnl ?? session.unrealised_pnl ?? 0);
      return acc;
    },
    { initial_capital: 0, cash: 0, equity: 0, realized_pnl: 0, unrealized_pnl: 0, currency }
  );

  totals.active_sessions = sessions.length;
  totals.total_return_percentage =
    totals.initial_capital > 0 ? ((totals.equity - totals.initial_capital) / totals.initial_capital) * 100 : 0;
  totals.available_balance = totals.cash;

  return totals;
}

// Totals over active sessions only. A stopped session keeps its frozen
// result in History but no longer counts towards the portfolio.
// A session holds money in its pair's quote currency (USD or EUR); amounts in
// different currencies are never added up, so there is one total per currency.
function aggregatePortfolio(sessions = [], activeStatuses = ACTIVE_STATUSES, currencies = []) {
  const active = sessions.filter((s) => activeStatuses.includes(String(s.status)));

  const groups = new Map();
  active.forEach((session) => {
    const currency = quoteCurrency(session.instrument_id, currencies);
    groups.set(currency, [...(groups.get(currency) ?? []), session]);
  });

  const byCurrency = [...groups.entries()].map(([currency, list]) => sumSessions(list, currency));
  const aggregate = byCurrency.length === 1 ? { ...byCurrency[0] } : sumSessions([], byCurrency.length ? null : "USD");

  aggregate.active_sessions = active.length;
  aggregate.by_currency = byCurrency;

  return aggregate;
}

function buildChartMarkers(trades, positions) {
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
      color: isLong ? gainTextColor() : lossColor(),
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
}

function buildBenchmark(session, marketCandles) {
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
}

export default function useTradingSessions({
  BASE_URL,
  endpoints = PAPER_ENDPOINTS,
  activeStatuses = ACTIVE_STATUSES,
  fallbackName = "Paper session",
  enabled = true,
}) {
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

  const [marketCandles, setMarketCandles] = useState([]);
  const [marketDataLoading, setMarketDataLoading] = useState(false);
  const [marketDataError, setMarketDataError] = useState("");

  const api = useApi(BASE_URL);

  // Last loaded details per session, so switching back shows them at once.
  const detailsCache = useRef(new Map());
  // Increases on every selection; a response for an older selection is ignored.
  const selectionRequest = useRef(0);

  const storeDetails = useCallback((data) => {
    if (data?.session?.id != null) detailsCache.current.set(String(data.session.id), data);
    setDetails(data);
  }, []);

  const tabFor = useCallback(
    (session) => (session && !activeStatuses.includes(String(session.status)) ? "history" : "active"),
    [activeStatuses]
  );

  const portfolio = useMemo(
    () => aggregatePortfolio(sessions, activeStatuses, currencies),
    [sessions, activeStatuses, currencies]
  );

  useEffect(() => {
    let cancelled = false;

    const fetchStrategies = async () => {
      setStrategiesLoading(true);
      setStrategiesError("");

      try {
        const response = await apiFetch(`${BASE_URL}/strategies/get`);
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
  }, [BASE_URL]);

  useEffect(() => {
    let cancelled = false;

    apiFetch(`${BASE_URL}/currencies`)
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

  // Current global settings, shown read-only in the wizard.
  const loadSettings = useCallback(async () => {
    const response = await apiFetch(`${BASE_URL}/settings`);

    if (!response.ok) {
      throw new Error(`Could not load your settings (${response.status}).`);
    }

    return response.json();
  }, [BASE_URL]);

  const refresh = useCallback(
    async (preferredSessionId = selectedSessionId) => {
      const request = ++selectionRequest.current;
      setLoading(true);
      setError("");

      try {
        const nextSessions = asArray(await api(endpoints.list));
        if (request !== selectionRequest.current) return;
        setSessions(nextSessions);

        const target =
          nextSessions.find((s) => String(s.id) === String(preferredSessionId)) ??
          nextSessions.find((s) => s.status === "running") ??
          nextSessions.find((s) => s.status === "paused") ??
          nextSessions[0] ??
          null;

        setSelectedSessionId(target ? String(target.id) : "");
        setListTab(tabFor(target));

        const nextDetails = target ? await api(endpoints.details(target.id)) : null;
        if (request === selectionRequest.current) storeDetails(nextDetails);
      } catch (e) {
        if (request === selectionRequest.current) setError(e.message || "Unable to load the sessions.");
      } finally {
        if (request === selectionRequest.current) setLoading(false);
      }
    },
    [api, endpoints, selectedSessionId, tabFor, storeDetails]
  );

  // Initial load only, once the page may load sessions.
  useEffect(() => {
    if (enabled) refresh("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled]);

  // Switches the right side at once: cached details, or else the session row
  // from the list (with empty metrics) until the full details arrive.
  const selectSession = async (id) => {
    const key = String(id);
    const request = ++selectionRequest.current;

    setSelectedSessionId(key);
    setError("");
    setLoading(false);

    const row = sessions.find((s) => String(s.id) === key);
    setDetails(detailsCache.current.get(key) ?? (row ? { session: row, performance: {} } : null));

    try {
      const data = await api(endpoints.details(id));
      if (request === selectionRequest.current) storeDetails(data);
    } catch (e) {
      if (request === selectionRequest.current) setError(e.message || "Unable to load this session.");
    }
  };

  const session = details?.session ?? null;

  // run (optional) wraps the request, for example to ask a 2FA code first.
  const sessionAction = async (action, sessionId = session?.id, run = (request) => request()) => {
    if (!sessionId) return;

    setBusy(true);
    setError("");

    try {
      const result = await run(() => api(endpoints.action(sessionId, action), { method: "POST" }));
      // Run again returns the new session; select it.
      await refresh(action === "rerun" ? result?.id ?? sessionId : sessionId);
    } catch (e) {
      if (!e?.cancelled) setError(e.message || `Unable to ${action} the session.`);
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

  const trades = useMemo(() => details?.trades ?? [], [details]);
  const orders = details?.orders ?? [];

  const benchmark = useMemo(() => buildBenchmark(session, marketCandles), [session, marketCandles]);

  const initialCapital = Number(session?.initial_capital ?? 0);
  const currentEquity = Number(session?.equity ?? session?.cash ?? initialCapital);
  const totalReturnAbs = initialCapital > 0 ? currentEquity - initialCapital : null;
  const rawUnrealised = session?.unrealized_pnl ?? session?.unrealised_pnl;
  const sessionUnrealised = rawUnrealised != null && Number.isFinite(Number(rawUnrealised)) ? Number(rawUnrealised) : null;

  const sessionCurrency = details?.performance?.currency ?? quoteCurrency(session?.instrument_id, currencies);

  const performance = {
    metrics: {
      ...(details?.performance?.metrics ?? details?.performance ?? calculateMetrics(session, trades)),
      total_return_abs: totalReturnAbs,
      total_net_profit: totalReturnAbs,
      total_return_percentage: totalReturnAbs != null ? (totalReturnAbs / initialCapital) * 100 : null,
      ...(sessionUnrealised != null && { net_unrealized_pnl: sessionUnrealised }),
      currency: sessionCurrency,
    },
    equity_curve: details?.equity_curve ?? [],
    trades,
    currency: sessionCurrency,
    updated_at: details?.analytics_updated_at ?? null,
    benchmark,
  };

  const chartMarkers = useMemo(() => buildChartMarkers(trades, positions), [trades, positions]);

  const strategyForSession =
    strategies.find((s) => String(getId(s)) === String(session?.strategy_id)) ?? null;

  const sessionName = session
    ? `${session.strategy_name ?? (strategyForSession ? getStrategyName(strategyForSession) : fallbackName)} #${session.id}`
    : "";

  const market = session ? marketName(session, currencies) : "—";

  // Chart data and analytics refresh on a fixed cadence while a session is shown.
  useEffect(() => {
    let cancelled = false;
    let timeoutId = null;

    // The details were just loaded by the selection, so the first run only
    // fetches the chart; later runs also refresh the analytics and the
    // portfolio, in parallel with the (slower) chart request.
    let firstRun = true;

    const refreshDetails = async () => {
      try {
        const [detailResponse, sessionResponse] = await Promise.all([
          api(endpoints.details(session.id)),
          api(endpoints.list),
        ]);

        if (!cancelled) {
          storeDetails(detailResponse);
          setSessions(asArray(sessionResponse));
        }
      } catch (detailError) {
        console.warn("Could not refresh the session performance:", detailError);
      }
    };

    const fetchMarketData = async () => {
      const detailsRequest = firstRun ? null : refreshDetails();
      firstRun = false;

      try {
        setMarketDataLoading(true);
        setMarketDataError("");

        const response = await api(endpoints.chart(session.id));
        if (cancelled) return;

        const chartData = Array.isArray(response?.data) ? response.data : [];
        setMarketCandles(chartData);
        setMarketDataError(chartData.length === 0 ? "No chart data is available for this session yet." : "");
      } catch (e) {
        console.error("Session chart data error:", e);
        if (!cancelled) setMarketDataError(e?.message || "Unable to load the chart data.");
      } finally {
        await detailsRequest;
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
  }, [api, endpoints, session?.id, storeDetails]);

  return {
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
    setError,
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
  };
}
