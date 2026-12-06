import React, {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";

import PaperTradingControls from "./components/PaperTradingControls";
import PortfolioOverview from "./components/PortfolioOverview";
import PerformanceOverview from "./components/PerformanceOverview";
import PaperTradingChart from "./components/charts/PaperTradingChart";
import OpenPositions from "./components/OpenPositions";
import TradeHistory from "./components/TradeHistory";
import OpenOrders from "./components/OpenOrders";
import SessionActivity from "./components/SessionActivity";

import "./css/paper-trading.css";


function toUnixSeconds(value) {
  if (value == null) return null;

  const numeric = Number(value);

  if (Number.isFinite(numeric)) {
    return Math.floor(
      numeric > 1e12 ? numeric / 1000 : numeric
    );
  }

  const parsed = new Date(value).getTime();

  return Number.isFinite(parsed)
    ? Math.floor(parsed / 1000)
    : null;
}

function getCandleClose(candle) {
  const close = Number(
    candle?.close ??
    candle?.c ??
    candle?.price
  );

  return Number.isFinite(close) && close > 0
    ? close
    : null;
}

const asArray = (value) =>
  Array.isArray(value)
    ? value
    : value?.items ??
    value?.strategies ??
    value?.sessions ??
    [];

const getId = (item) =>
  item?.id ??
  item?.strategy_id ??
  item?.strategyId;

const getStrategyName = (item) =>
  item?.title ??
  item?.name ??
  item?.strategy_name ??
  `Strategy ${getId(item) ?? ""}`;

const getInstrumentId = (item) =>
  item?.instrument_id ??
  item?.instrumentId ??
  item?.crypto1 ??
  item?.crypto2;

const getCryptoId = (item) =>
  item?.crypto1 ??
  item?.crypto_id ??
  item?.cryptoId;

const getTimeframe = (item) =>
  item?.timeframe ??
  item?.timeFrame;

const getInstrument = (item, currencies = []) => {
  if (!item) return "—";

  const instrumentId = getInstrumentId(item);

  if (instrumentId == null) return "—";

  const currency = currencies.find(
    (c) => String(c.id) === String(instrumentId)
  );

  if (!currency) {
    return `Unknown (${instrumentId})`;
  }

  if (currency.base_asset && currency.quote_asset) {
    return `${currency.base_asset}${currency.quote_asset}`;
  }

  return `Unknown (${instrumentId})`;
};

const getConfig = (strategy) =>
  strategy?.parameters ??
  strategy?.configuration ??
  strategy?.config ??
  {};

const fmtMoney = (value, currency = "USD") => {
  const n = Number(value);

  return Number.isFinite(n)
    ? new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(n)
    : "—";
};

function calculateMetrics(session, trades = []) {
  const closed = trades.filter(
    (t) =>
      t.net_pnl != null ||
      t.pnl != null ||
      t.realized_pnl != null ||
      t.realised_pnl != null
  );

  const pnls = closed
    .map((t) =>
      Number(
        t.net_pnl ??
        t.pnl ??
        t.realized_pnl ??
        t.realised_pnl ??
        0
      )
    )
    .filter(Number.isFinite);

  const wins = pnls.filter((p) => p > 0);
  const losses = pnls.filter((p) => p < 0);

  const initial = Number(session?.initial_capital ?? 0);

  const equity = Number(
    session?.equity ??
    session?.cash ??
    initial
  );

  let peak = initial;
  let running = initial;
  let maxDrawdown = 0;

  pnls.forEach((pnl) => {
    running += pnl;
    peak = Math.max(peak, running);

    if (peak > 0) {
      maxDrawdown = Math.max(
        maxDrawdown,
        ((peak - running) / peak) * 100
      );
    }
  });

  const totalPnl = pnls.reduce(
    (sum, p) => sum + p,
    0
  );

  const totalReturn =
    initial > 0
      ? ((equity - initial) / initial) * 100
      : null;

  const grossWins = wins.reduce(
    (sum, p) => sum + p,
    0
  );

  const grossLosses = Math.abs(
    losses.reduce((sum, p) => sum + p, 0)
  );

  return {
    total_return_percentage: totalReturn,

    win_rate: pnls.length
      ? (wins.length / pnls.length) * 100
      : null,

    max_drawdown_percentage: pnls.length
      ? maxDrawdown
      : null,

    number_of_trades: pnls.length,

    profit_factor:
      grossLosses > 0
        ? grossWins / grossLosses
        : grossWins > 0
          ? null
          : 0,

    sharpe_ratio: null,

    net_realized_pnl: totalPnl,
  };
}

function aggregatePortfolio(sessions = []) {
  const aggregate = sessions.reduce(
    (acc, session) => {
      acc.initial_capital += Number(
        session.initial_capital ?? 0
      );

      acc.cash += Number(session.cash ?? 0);

      acc.equity += Number(
        session.equity ??
        session.cash ??
        0
      );

      acc.realized_pnl += Number(
        session.realized_pnl ??
        session.realised_pnl ??
        0
      );

      acc.unrealized_pnl += Number(
        session.unrealized_pnl ??
        session.unrealised_pnl ??
        0
      );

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

  aggregate.total_return_percentage =
    aggregate.initial_capital > 0
      ? (
        (aggregate.equity - aggregate.initial_capital) /
        aggregate.initial_capital
      ) * 100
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

export default function PaperTradePage({
  BASE_URL = "http://localhost:8001",
  userId,
  onSelectTrade,
  onSelectPosition,
}) {
  const [strategies, setStrategies] = useState([]);
  const [strategiesLoading, setStrategiesLoading] = useState(true);
  const [strategiesError, setStrategiesError] = useState("");

  const [currencies, setCurrencies] = useState([]);

  const [selectedStrategyId, setSelectedStrategyId] = useState("");

  const [sessions, setSessions] = useState([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");

  const [details, setDetails] = useState(null);
  const [portfolio, setPortfolio] = useState(null);

  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);

  const [error, setError] = useState("");

  const [activeTab, setActiveTab] = useState("trades");
  const [confirmStop, setConfirmStop] = useState(false);

  const [marketCandles, setMarketCandles] = useState([]);
  const [marketDataLoading, setMarketDataLoading] = useState(false);
  const [marketDataError, setMarketDataError] = useState("");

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
          throw new Error(
            body.detail ||
            body.message ||
            `Failed to load strategies (${response.status})`
          );
        }

        const loadedStrategies = asArray(body);

        if (!cancelled) {
          setStrategies(loadedStrategies);
        }
      } catch (error) {
        if (!cancelled) {
          setStrategies([]);
          setStrategiesError(
            error.message || "Unable to load saved strategies."
          );
        }
      } finally {
        if (!cancelled) {
          setStrategiesLoading(false);
        }
      }
    };

    fetchStrategies();

    return () => {
      cancelled = true;
    };
  }, [BASE_URL, userId]);

  useEffect(() => {
    let cancelled = false;

    const fetchCurrencies = async () => {
      try {
        const response = await fetch(
          `${BASE_URL}/currencies`
        );

        if (!response.ok) {
          throw new Error(
            `Failed to load currencies (${response.status})`
          );
        }

        const data = await response.json();

        if (!cancelled) {
          setCurrencies(asArray(data));
        }
      } catch (error) {
        console.error("Could not load currencies:", error);

        if (!cancelled) {
          setCurrencies([]);
        }
      }
    };

    fetchCurrencies();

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

      const response = await fetch(
        `${BASE_URL}${path}`,
        {
          ...options,

          headers: {
            "Content-Type": "application/json",
            "user-id": String(id),
            ...(options.headers || {}),
          },
        }
      );

      const body = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          body.detail ||
          body.message ||
          `Request failed (${response.status})`
        );
      }

      return body;
    },
    [BASE_URL, userId]
  );

  const selectedStrategy = useMemo(
    () =>
      strategies.find(
        (s) => String(getId(s)) === String(selectedStrategyId)
      ) ?? null,
    [strategies, selectedStrategyId]
  );

  const validStrategy = Boolean(
    selectedStrategy &&
    Number(getId(selectedStrategy)) > 0
  );

  const config = useMemo(
    () => getConfig(selectedStrategy),
    [selectedStrategy]
  );

  const refresh = useCallback(
    async (preferredSessionId = selectedSessionId) => {
      setLoading(true);
      setError("");

      try {
        const [sessionResponse] = await Promise.all([
          api("/paper-trading/sessions/get"),
        ]);

        const nextSessions = asArray(sessionResponse);

        setSessions(nextSessions);

        setPortfolio(aggregatePortfolio(nextSessions));

        const target =
          nextSessions.find(
            (s) => String(s.id) === String(preferredSessionId)
          ) ??
          nextSessions.find((s) => s.status === "running") ??
          nextSessions[0] ??
          null;

        setSelectedSessionId(
          target ? String(target.id) : ""
        );

        if (target) {
          const detailResponse = await api(
            `/paper-trading/sessions/get_details/${target.id}`
          );

          setDetails(detailResponse);
        } else {
          setDetails(null);
        }
      } catch (e) {
        setError(
          e.message || "Unable to load paper-trading data."
        );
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

    if (!id) {
      setDetails(null);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await api(
        `/paper-trading/sessions/get_details/${id}`
      );

      setDetails(response);
    } catch (e) {
      setError(
        e.message || "Unable to load this session."
      );
    } finally {
      setLoading(false);
    }
  };

  const startSession = async () => {
    if (!validStrategy || starting) {
      return;
    }

    setStarting(true);
    setError("");

    try {
      const created = await api(
        `/paper-trading/sessions/start?strategy_id=${encodeURIComponent(
          getId(selectedStrategy)
        )}`,
        {
          method: "POST",
        }
      );

      const createdSession = created.session ?? created;

      if (!createdSession?.id) {
        throw new Error(
          "The backend started the request but did not return a session ID."
        );
      }

      setSelectedStrategyId("");

      await refresh(createdSession.id);
    } catch (e) {
      setError(
        e.message || "Could not start the paper-trading session."
      );
    } finally {
      setStarting(false);
    }
  };

  const session =
    details?.session ??
    null;

  // Closed positions stay in the table as 'flat' rows with quantity 0.
  const positions = useMemo(
    () =>
      (details?.positions ?? []).filter(
        (position) =>
          Math.abs(Number(position.quantity ?? 0)) > 0 &&
          String(position.side ?? "").toLowerCase() !== "flat"
      ),
    [details]
  );

  const trades =
    details?.trades ??
    [];

  const orders =
    details?.orders ??
    [];


  const paperBenchmark = useMemo(() => {
    const initialCapital = Number(session?.initial_capital ?? 0);

    if (
      initialCapital <= 0 ||
      !Array.isArray(marketCandles) ||
      marketCandles.length === 0
    ) {
      return {
        returnPct: null,
        returnAbs: null,
        data: [],
      };
    }

    const sessionStart = toUnixSeconds(
      session?.created_at ?? session?.started_at
    );

    const candles = marketCandles
      .map((candle) => ({
        timestamp:
          candle.timestamp ??
          candle.time ??
          candle.open_time ??
          candle.datetime,
        time: toUnixSeconds(
          candle.timestamp ??
          candle.time ??
          candle.open_time ??
          candle.datetime
        ),
        close: getCandleClose(candle),
      }))
      .filter(
        (candle) =>
          candle.time !== null &&
          candle.close !== null &&
          (sessionStart === null || candle.time >= sessionStart)
      )
      .sort((a, b) => a.time - b.time);

    if (candles.length === 0) {
      return {
        returnPct: null,
        returnAbs: null,
        data: [],
      };
    }

    const firstPrice = candles[0].close;
    const latestPrice = candles[candles.length - 1].close;

    const benchmarkValue = (price) =>
      initialCapital * (price / firstPrice);

    const finalValue = benchmarkValue(latestPrice);
    const returnAbs = finalValue - initialCapital;
    const returnPct = (returnAbs / initialCapital) * 100;

    return {
      returnPct,
      returnAbs,
      data: candles.map((candle) => ({
        timestamp: new Date(candle.time * 1000).toISOString(),
        price: candle.close,
      })),
    };
  }, [session, marketCandles]);


  const initialCapital = Number(session?.initial_capital ?? 0);

  const currentEquity = Number(
    session?.equity ??
    session?.cash ??
    initialCapital
  );

  const normalizedPositions = useMemo(
    () =>
      positions.map((position) => ({
        ...position,

        symbol:
          position.symbol ??
          position.instrument_symbol ??
          getInstrument(position, currencies),
      })),
    [positions, currencies]
  );

  const totalReturnAbs = initialCapital > 0
    ? currentEquity - initialCapital
    : null;

  const performance = {
    metrics: {
      ...(details?.performance?.metrics ??
        details?.performance ??
        calculateMetrics(session, trades)),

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

      return Number.isFinite(milliseconds)
        ? Math.floor(milliseconds / 1000)
        : null;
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
        text: isLong ? "Long" : "Short"
      });
    };

    const addExitMarker = (timestamp, pnl) => {
      const time = toMarkerTime(timestamp);
      if (time === null) return;

      markers.push({
        time,
        position: "aboveBar",
        color: "#6b7280",
        shape: "circle",
        text: "Exit"
      });
    };

    // Closed trades contain both entry and exit timestamps.
    (trades ?? []).forEach((trade) => {
      addEntryMarker(trade.side, trade.entry_timestamp);

      if (trade.exit_timestamp) {
        addExitMarker(trade.exit_timestamp, trade.net_pnl);
      }
    });

    (positions ?? []).forEach((position) => {
      const timestamp = toMarkerTime(position.entry_timestamp);
      if (timestamp === null) return;

      const alreadyAdded = markers.some(
        (marker) =>
          marker.time === timestamp &&
          marker.text === (
            String(position.side).toLowerCase() === "short"
              ? "Short"
              : "Long"
          )
      );

      if (!alreadyAdded) {
        addEntryMarker(position.side, position.entry_timestamp);
      }
    });

    return markers.sort((a, b) => a.time - b.time);
  }, [trades, positions]);

  // Find the saved strategy belonging to the selected session.
  const strategyForSession = strategies.find(
    (s) =>
      String(getId(s)) === String(session?.strategy_id)
  ) ?? null;


  const sessionName =
    session?.strategy_name ??
    getStrategyName(strategyForSession) ??
    "Paper session";


  const instrument =
    session?.symbol ??
    session?.instrument_symbol ??
    getInstrument(session, currencies) ??
    getInstrument(strategyForSession, currencies);


  const timeframe =
    getTimeframe(session) ??
    getTimeframe(strategyForSession) ??
    "—";


  const status = session?.status ?? "not_started";

  useEffect(() => {
    let cancelled = false;
    let timeoutId = null;

    const REFRESH_INTERVAL = 60000;

    const fetchMarketData = async () => {
      if (!session?.id) {
        setMarketCandles([]);
        setMarketDataError("");
        setMarketDataLoading(false);
        return;
      }

      try {
        setMarketDataLoading(true);
        setMarketDataError("");

        const endpoint =
          `/paper-trading/sessions/${encodeURIComponent(session.id)}/chart`;

        const response = await api(endpoint);

        if (cancelled) return;

        const chartData = Array.isArray(response?.data)
          ? response.data
          : [];

        setMarketCandles(chartData);

        if (chartData.length === 0) {
          setMarketDataError(
            "No chart data is available for this session yet."
          );
        } else {
          setMarketDataError("");
        }

        // Refresh the session's analytics on the same cadence as the chart.
        // This keeps the live equity curve current without changing the session.
        try {
          const [detailResponse, sessionResponse] = await Promise.all([
            api(
              `/paper-trading/sessions/get_details/${encodeURIComponent(session.id)}`
            ),
            api("/paper-trading/sessions/get"),
          ]);
          if (!cancelled) {
            setDetails(detailResponse);
            const nextSessions = asArray(sessionResponse);
            setSessions(nextSessions);
            setPortfolio(aggregatePortfolio(nextSessions));
          }
        } catch (detailError) {
          console.warn("Could not refresh paper-trading performance:", detailError);
        }
      } catch (error) {
        console.error("Paper-trading chart data error:", error);

        if (!cancelled) {
          setMarketDataError(
            error?.message || "Unable to load paper-trading chart data."
          );
        }
      } finally {
        if (!cancelled) {
          setMarketDataLoading(false);

          // Schedule the next request only after this request finishes.
          timeoutId = setTimeout(fetchMarketData, REFRESH_INTERVAL);
        }
      }
    };

    if (session?.id) {
      setMarketCandles([]);
      setMarketDataError("");
      fetchMarketData();
    } else {
      setMarketCandles([]);
      setMarketDataError("");
      setMarketDataLoading(false);
    }

    return () => {
      cancelled = true;

      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [api, session?.id]);

  const sessionAction = async (action) => {
    if (!session?.id) {
      return;
    }

    setLoading(true);
    setError("");

    try {
      await api(
        `/paper-trading/sessions/${session.id}/${action}`,
        {
          method: "POST",
        }
      );

      await refresh(session.id);
    } catch (e) {
      setError(
        e.message || `Unable to ${action} session.`
      );
    } finally {
      setLoading(false);
    }
  };

  const configurationEntries = Object.entries(
    config || {}
  ).filter(
    ([, value]) => value !== undefined && value !== null
  );

  const activeStatus = String(status).toLowerCase();

  const statusTone =
    activeStatus === "running"
      ? "success"
      : activeStatus === "paused"
        ? "warning"
        : "neutral";

  return (
    <main className="paper-page">

      {/* Page header */}
      <header className="paper-page__header">
        <div className="paper-page__heading">
          <div className="paper-page__eyebrow">
            STRATFORGE / PAPER TRADING
          </div>

          <div className="paper-page__title-row">
            <h1>Paper Trading</h1>

            <span
              className={`sf-status sf-status--${statusTone}`}
            >
              <span className="sf-status__dot" />
              {activeStatus.replace("_", " ")}
            </span>
          </div>

          <p className="paper-page__subtitle">
            Run saved strategies against live market data
            without risking real capital.
          </p>

          {session && (
            <div className="paper-page__context">
              <span>{sessionName}</span>
              <i />
              <span>{instrument}</span>
              <i />
              <span>{timeframe}</span>
            </div>
          )}
        </div>

        <div className="paper-page__header-actions">
          <button
            className="sf-button sf-button--secondary"
            onClick={() => refresh()}
            disabled={loading}
          >
            {loading ? "Refreshing…" : "Refresh"}
          </button>
        </div>
      </header>


      {/* General errors */}
      {error && (
        <div
          className="sf-alert sf-alert--error"
          role="alert"
        >
          {String(error)}
        </div>
      )}


      {/* Strategy selection */}
      <section className="paper-section strategy-picker">
        <div className="paper-section__heading">
          <div>
            <h2>Start a new session</h2>

            <p>
              Select one of your saved strategies to configure
              a separate paper-trading session.
            </p>
          </div>
        </div>

        <div className="strategy-picker__row">
          <label htmlFor="saved-strategy-select">
            Saved strategy
          </label>

          <select
            id="saved-strategy-select"
            value={selectedStrategyId}
            onChange={(e) =>
              setSelectedStrategyId(e.target.value)
            }
            disabled={strategiesLoading || starting}
          >
            <option value="">
              {strategiesLoading
                ? "Loading strategies…"
                : "Choose a strategy"}
            </option>

            {strategies.map((item) => (
              <option
                key={getId(item)}
                value={getId(item)}
              >
                {getStrategyName(item)}
              </option>
            ))}
          </select>

          {strategiesError && (
            <div
              className="sf-alert sf-alert--error"
              role="alert"
            >
              {strategiesError}
            </div>
          )}

          <button
            className="sf-button sf-button--primary"
            onClick={startSession}
            disabled={
              !validStrategy ||
              starting ||
              strategiesLoading
            }
          >
            {starting ? "Starting…" : "Start session"}
          </button>
        </div>


        {selectedStrategy ? (
          <div className="strategy-preview">
            <div className="strategy-preview__top">
              <strong>
                {getStrategyName(selectedStrategy)}
              </strong>

              <span>
                {selectedStrategy.principle ??
                  selectedStrategy.strategy_type ??
                  "Saved strategy"}
              </span>
            </div>

            <div className="strategy-preview__facts">
              <span>
                <small>Cryptocurrency</small>

                <b>
                  {getInstrument(selectedStrategy, currencies)}

                  {selectedStrategy.crypto2 != null &&
                    ` / ${getInstrument(
                      { crypto1: selectedStrategy.crypto2 },
                      currencies
                    )}`}
                </b>
              </span>

              <span>
                <small>Timeframe</small>
                <b>
                  {selectedStrategy.timeframe ?? "—"}
                </b>
              </span>
            </div>

            {configurationEntries.length > 0 && (
              <div className="strategy-preview__config">
                <small>Configuration</small>

                <div>
                  {configurationEntries.map(([key, value]) => (
                    <span key={key}>
                      <b>{key.replaceAll("_", " ")}</b>

                      {typeof value === "object"
                        ? JSON.stringify(value)
                        : String(value)}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {Object.keys(config || {}).length === 0 && (
              <p className="strategy-preview__empty">
                No additional parameters are configured
                for this strategy.
              </p>
            )}
          </div>
        ) : (
          <p className="strategy-picker__hint">
            Choose a valid saved strategy to enable
            session creation.
          </p>
        )}

        {!strategiesLoading && strategies.length === 0 && (
          <div className="sf-empty sf-empty--compact">
            <strong>No saved strategies found</strong>

            <span>
              Create and save a strategy before starting
              paper trading.
            </span>
          </div>
        )}
      </section>


      {/* Portfolio overview */}
      <PortfolioOverview portfolio={portfolio ?? {}} />


      {/* Sessions */}
      <section className="paper-section">
        <div className="paper-section__heading">
          <div>
            <h2>Sessions</h2>

            <p>
              Each session has independent starting capital
              and performance. The portfolio above combines them.
            </p>
          </div>

          <span className="sf-count">
            {sessions.length}
          </span>
        </div>

        {sessions.length ? (
          <div className="sf-table-wrap">
            <table className="sf-table">
              <thead>
                <tr>
                  <th>Strategy / session</th>
                  <th>Instrument</th>
                  <th>Status</th>
                  <th>Starting capital</th>
                  <th>Current equity</th>
                  <th>Return</th>
                  <th />
                </tr>
              </thead>

              <tbody>
                {sessions.map((item) => {
                  const itemStrategy = strategies.find(
                    (s) =>
                      String(getId(s)) ===
                      String(item.strategy_id)
                  );

                  const initial = Number(
                    item.initial_capital ?? 0
                  );

                  const equity = Number(
                    item.equity ?? item.cash ?? 0
                  );

                  const ret =
                    initial > 0
                      ? ((equity - initial) / initial) * 100
                      : 0;

                  return (
                    <tr
                      key={item.id}
                      className="sf-table-row--clickable"
                      onClick={() => selectSession(item.id)}
                      aria-selected={
                        String(item.id) ===
                        String(selectedSessionId)
                      }
                    >
                      <td className="sf-table__primary">
                        {item.strategy_name ??
                          getStrategyName(itemStrategy)}

                        <small>#{item.id}</small>
                      </td>

                      <td>
                        {item.symbol ??
                          item.instrument_symbol ??
                          getInstrument(item, currencies) ??
                          getInstrument(itemStrategy, currencies)}
                      </td>

                      <td>
                        <span
                          className={`sf-status sf-status--${item.status === "running"
                            ? "success"
                            : item.status === "paused"
                              ? "warning"
                              : "neutral"
                            }`}
                        >
                          {item.status}
                        </span>
                      </td>

                      <td>{fmtMoney(initial)}</td>

                      <td>{fmtMoney(equity)}</td>

                      <td
                        className={"sf--value"}
                      >
                        {ret.toFixed(2)}%
                      </td>

                      <td>
                        <button
                          className="sf-button sf-button--secondary"
                          onClick={(e) => {
                            e.stopPropagation();
                            selectSession(item.id);
                          }}
                        >
                          View
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="sf-empty">
            <strong>No paper-trading sessions yet</strong>

            <span>
              Select a saved strategy above and start
              your first session.
            </span>
          </div>
        )}
      </section>


      {/* Selected session details */}
      {session && (
        <>
          <PaperTradingControls
            status={status}
            session={session}
            onStart={null}
            onPause={() => sessionAction("pause")}
            onResume={() => sessionAction("resume")}
            onStop={() => setConfirmStop(true)}
          />


          <div className="paper-section__heading">
            <div>
              <h2>
                {sessionName} — session details
              </h2>

              <p>
                Metrics and activity below belong only
                to this session.
              </p>
            </div>

            <span className="sf-status sf-status--neutral">
              Starting capital: {fmtMoney(session.initial_capital)}
            </span>
          </div>


          <section className="paper-layout paper-layout--chart">
            {marketDataLoading && marketCandles.length === 0 ? (
              <div className="sf-chart-placeholder">
                Loading chart data...
              </div>
            ) : marketCandles.length === 0 ? (
              <div className="sf-chart-placeholder">
                {marketDataError || "No chart data is available for this session yet."}
              </div>
            ) : (
              <PaperTradingChart
                candles={marketCandles}
                markers={chartMarkers}
                symbol={instrument}
                timeframe={timeframe}
                isLive={status === "running"}
                loading={marketDataLoading}
                error={marketDataError}
              />
            )}
          </section>

          <section className="paper-section">
            <div className="paper-section__heading">
              <div>
                <h2>Open positions</h2>
                <p>Positions held by this session only.</p>
              </div>
              <span className="sf-count">{normalizedPositions.length}</span>
            </div>
            <OpenPositions
              positions={normalizedPositions}
              currencies={currencies}
              onSelect={onSelectPosition}
            />
          </section>

          <PerformanceOverview performance={performance} />

          <section className="paper-section">
            <div className="paper-section__heading">
              <div>
                <h2>Session activity</h2>

                <p>
                  Trades, orders and events for this session.
                </p>
              </div>
            </div>

            <div
              className="sf-tabs"
              role="tablist"
              aria-label="Paper trading activity"
            >
              <button
                className={
                  activeTab === "trades" ? "is-active" : ""
                }
                onClick={() => setActiveTab("trades")}
                role="tab"
                aria-selected={activeTab === "trades"}
              >
                Trade history
              </button>

              <button
                className={
                  activeTab === "orders" ? "is-active" : ""
                }
                onClick={() => setActiveTab("orders")}
                role="tab"
                aria-selected={activeTab === "orders"}
              >
                Orders
              </button>

              <button
                className={
                  activeTab === "activity" ? "is-active" : ""
                }
                onClick={() => setActiveTab("activity")}
                role="tab"
                aria-selected={activeTab === "activity"}
              >
                Activity log
              </button>
            </div>

            {activeTab === "trades" && (
              <TradeHistory
                trades={trades}
                currencies={currencies}
                onSelect={onSelectTrade}
              />
            )}

            {activeTab === "orders" && (
              <OpenOrders
                orders={orders}
                currencies={currencies}
              />
            )}

            {activeTab === "activity" && (
              <SessionActivity
                activity={details?.activity ?? []}
              />
            )}
          </section>
        </>
      )}


      {/* Stop session confirmation */}
      {confirmStop && (
        <div
          className="sf-modal-backdrop"
          role="presentation"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) {
              setConfirmStop(false);
            }
          }}
        >
          <div
            className="sf-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="stop-title"
          >
            <div className="sf-modal__icon sf-modal__icon--danger">
              !
            </div>

            <h2 id="stop-title">
              Stop paper-trading session?
            </h2>

            <p>
              This stops only the selected session and
              requests closure of its open positions.
              Other sessions continue running.
            </p>

            <div className="sf-modal__actions">
              <button
                className="sf-button sf-button--secondary"
                onClick={() => setConfirmStop(false)}
              >
                Cancel
              </button>

              <button
                className="sf-button sf-button--danger"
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