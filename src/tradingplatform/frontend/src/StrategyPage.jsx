import { useEffect, useState, useMemo, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import PrincipleSelector from "./components/PrincipleSelector";
import CryptoSelector from "./components/CryptoSelector";
import TimeframeSelector from "./components/TimeframeSelector";
import TimeRangeSelector from "./components/TimeRangeSelector";
import TradeDirectionSelector from "./components/TradeDirectionSelector";
import { DIRECTION_PRINCIPLES, DIRECTION_LABELS } from "./components/tradeDirection";
import StrategyParameters from "./components/StrategyParameters";
import { FEATURES } from "./components/FeatureLibraryModal";
import StrategySummary from "./components/StrategySummary";
import RuleBasedParameters from "./components/RuleBasedParameters";
import MeanReversionChart from "./components/charts/MeanReversionChart";
import TrendFollowingChart from "./components/charts/TrendFollowingChart";
import PairsTradingChart from "./components/charts/PairsTradingChart";
import RuleBasedChart from "./components/charts/RuleBasedChart";
import StrategyLogicSummary, { ChartLegend, DataRangeSummary } from "./components/StrategyLogicSummary";
import BacktestHistory from "./components/BacktestHistory";
import ErrorModal from "./helpers/ErrorModal";
import "./css/strategy-workspace.css";

// Integrated Backtest Components
import EquityCurve from "./components/charts/EquityCurve";
import BacktestMetrics from "./components/BacktestMetrics";
import SlippageSensitivity from "./components/SlippageSensitivity";
import TradeLogTable from "./components/TradeLogTable";
import InfoTip from "./components/InfoTip";
import MinimumOrderWarning from "./components/MinimumOrderWarning";
import ErrorBoundary from "./components/ErrorBoundary";
import { STRATEGY_TIPS } from "./components/strategyTips";
import { candleTimesFromData, snapToCandleTime } from "./components/charts/chartFocus";
import { apiFetch } from "./helpers/auth";
import { DEFAULT_MAKER_FEE, DEFAULT_TAKER_FEE } from "./helpers/fees";
import { currencySign, quoteCurrency } from "./components/sessions/sessionUtils";

const DAY_MS = 24 * 60 * 60 * 1000;
// Last day of market data a backtest may use. Keep equal to
// BacktestService.BACKTEST_DATA_END in the backend.
const BACKTEST_DATA_END = "2026-09-30";
// Days of candles loaded either side of a selected trade that is not in the
// preview (1m, 5m and 15m previews only hold the last 10,080 candles of
// their range: 7, 35 and 105 days).
const TRADE_WINDOW_DAYS = { "1m": 1, "5m": 3, "15m": 7, "1h": 10, "4h": 40, "1d": 150 };
// Review & refine (step 04) is pink, so a trade selected there is too.
const REVIEW_TONE = { tone: "pink", color: "#E85DAF" };
// Wait this long after the last settings change before saving automatically.
const AUTOSAVE_DELAY_MS = 800;

const EXIT_REASON_LABELS = {
  target: "target",
  stop: "stop loss",
  time: "time limit",
  force_close: "end of backtest",
};

function formatFocusDate(timestamp) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-US", {
    month: "short",
    day: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatFillPrice(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "-";
  return number.toLocaleString("en-US", { maximumFractionDigits: number >= 100 ? 2 : 6 });
}

// Turns a trade-log row into the focus object the price charts understand.
function buildTradeFocus(trade, trades, isPairs, symA, symB) {
  if (!trade) return null;

  const index = (trades || []).indexOf(trade);
  const number = trade.id ?? (index >= 0 ? index + 1 : "?");
  // Spot backtests record buy/sell; they are shown as a long entry and an exit.
  const rawAction = String(trade.action || "").toLowerCase();
  const action = rawAction === "buy" ? "long" : rawAction === "sell" ? "exit" : rawAction;
  const actionLabel = action ? action.charAt(0).toUpperCase() + action.slice(1) : "Trade";

  const fill = isPairs
    ? `filled at ${symA} ${formatFillPrice(trade.price)} / ${symB} ${formatFillPrice(trade.price_b)}`
    : `filled at ${formatFillPrice(trade.price)}`;

  const signal =
    action === "long" ? "signal: long entry"
      : action === "short" ? "signal: short entry"
        : trade.exit_reason ? `signal: exit ${EXIT_REASON_LABELS[trade.exit_reason] || trade.exit_reason}`
          : "signal: exit";

  return {
    key: `${index}-${trade.timestamp}`,
    timestamp: trade.timestamp,
    action,
    ...REVIEW_TONE,
    title: `#${number}`,
    markerText: `Trade #${number}`,
    detail: [actionLabel, formatFocusDate(trade.timestamp), fill, signal].filter(Boolean).join(" · "),
  };
}

export function StrategyChart({ result, currencies, startDate, endDate, focusedTrade = null, onClearFocus }) {
  if (!result) return null;

  const chartProps = { result, currencies, startDate, endDate, focusedTrade, onClearFocus };

  let strategyChart;
  switch (result.principle) {
    case "mean_reversion":
      strategyChart = <MeanReversionChart {...chartProps} />;
      break;
    case "trend_following":
      strategyChart = <TrendFollowingChart {...chartProps} />;
      break;
    case "pairs_trading":
      strategyChart = <PairsTradingChart {...chartProps} />;
      break;
    case "rule_based":
      strategyChart = <RuleBasedChart {...chartProps} />;
      break;
    default:
      strategyChart = <div>Unknown strategy type.</div>;
  }

  return <div className="strategy-charts">{strategyChart}</div>;
}

export default function StrategyPage({ BASE_URL, builderMode, currencies, principles, settings, onClose, onStrategiesChanged }) {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const processedRouteRef = useRef("");
  const [pendingRouteBacktest, setPendingRouteBacktest] = useState(false);

  const [savedStrategies, setSavedStrategies] = useState([]);
  const [selectedStrategyId, setSelectedStrategyId] = useState("");
  const [loadingStrategies, setLoadingStrategies] = useState(false);

  const [strategyName, setStrategyName] = useState("");
  // Title of the strategy as stored; a different title saves a new strategy.
  const [savedTitle, setSavedTitle] = useState("");
  const [showRenameChoice, setShowRenameChoice] = useState(false);
  // The step whose Save button was pressed, so its errors show in that step.
  const [saveContext, setSaveContext] = useState("configuration");
  const [principle, setPrinciple] = useState("");
  const [crypto1, setCrypto1] = useState("");
  // Capital, prices and results are in the quote currency of the pair (USD or EUR).
  const quote = quoteCurrency(crypto1, currencies);
  const sign = currencySign(quote);
  const [crypto2, setCrypto2] = useState("");
  const [timeframe, setTimeframe] = useState("");
  const [datasetStartDate, setDatasetStartDate] = useState("2016-01-01");
  const [trainSplit, setTrainSplit] = useState(50);
  const [dataRange, setDataRange] = useState({ start: null, end: null });

  const [parameters, setParameters] = useState([]);
  const [parameterValues, setParameterValues] = useState({});
  const [previewResult, setPreviewResult] = useState(null);

  // Unified Backtest States
  const [positionSizing, setPositionSizing] = useState(settings.positionSizing || "fixed");
  const [positionAllocation, setPositionAllocation] = useState(settings.positionAllocation ?? 100);
  const [trainResult, setTrainResult] = useState(null);
  const [testResult, setTestResult] = useState(null);
  const [combinedResult, setCombinedResult] = useState(null);
  // The result whose minimum order warning the user closed; a new run shows it again.
  const [dismissedOrderWarning, setDismissedOrderWarning] = useState(null);
  const skippedOrders = Number(combinedResult?.metrics?.skipped_orders_below_minimum) || 0;
  const firstSkippedOrder = combinedResult?.metrics?.first_skipped_order || null;
  const backtestStartCapital = Number(combinedResult?.metrics?.starting_capital) || 0;
  // Orders usually only get too small after losses and costs have shrunk
  // the account; then more capital or allocation would not help.
  const skippedAfterDepletion = Boolean(
    firstSkippedOrder && backtestStartCapital > 0 && Number(firstSkippedOrder.equity) < backtestStartCapital * 0.5
  );
  const [bnhReturnPct, setBnhReturnPct] = useState(0);
  const [bnhReturnAbs, setBnhReturnAbs] = useState(0);
  const [activeView, setActiveView] = useState("overview");
  const [dataTab, setDataTab] = useState("combined");
  const [focusedTrade, setFocusedTrade] = useState(null);
  const [focusedTradeCycle, setFocusedTradeCycle] = useState(null);
  // Candles around a selected trade that lies outside the preview chart.
  const [tradeWindow, setTradeWindow] = useState({ key: null, result: null, error: "" });
  const [backtestHistory, setBacktestHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [selectedHistoryRunId, setSelectedHistoryRunId] = useState(null);
  const [showDeleteConfirmation, setShowDeleteConfirmation] = useState(false);
  const [modalMessage, setModalMessage] = useState("");
  const [deleteStrategyName, setDeleteStrategyName] = useState("");
  const [deleteBlockedReason, setDeleteBlockedReason] = useState("");
  const [isCheckingDelete, setIsCheckingDelete] = useState(false);

  const [loading, setLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  // `loading` is shared by the preview and the backtest; this one is only
  // true while a backtest runs, so saving (which refreshes the preview) is
  // not shown as a running backtest.
  const [isBacktesting, setIsBacktesting] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [error, setError] = useState("");
  const [errorContext, setErrorContext] = useState("");
  const [criticalError, setCriticalError] = useState("");

  function showContextualError(message, context = "configuration") {
    setError(message);
    setErrorContext(context);
  }

  function clearContextualError() {
    setError("");
    setErrorContext("");
  }

  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  // Counts settings changes, so an automatic save starts after each change and
  // a save only clears the unsaved state when nothing changed while it ran.
  const changeVersionRef = useRef(0);
  const [settingsVersion, setSettingsVersion] = useState(0);
  const autoSaveRef = useRef(null);

  function markSettingsChanged() {
    setHasUnsavedChanges(true);
    changeVersionRef.current += 1;
    setSettingsVersion(changeVersionRef.current);
  }
  const [previewSuccess, setPreviewSuccess] = useState(false);

  // Saved strategies are also loaded when creating a new one, so step 04 can
  // show earlier backtest runs straight away.
  useEffect(() => {
    if (builderMode === "edit" || builderMode === "history" || builderMode === "create") {
      fetchSavedStrategies();
    }
  }, [builderMode]);

  useEffect(() => {
    if (builderMode !== "edit") return;

    const strategyId = searchParams.get("strategy_id");

    // No strategy ID means the user wants the selection screen.
    if (!strategyId) {
      setSelectedStrategyId("");
      setPendingRouteBacktest(false);
      processedRouteRef.current = "";
    }
  }, [builderMode, searchParams]);

  // Pairs Trading needs data for both assets, so the usable range is the
  // overlap of the two (e.g. SOL only has data from mid 2021).
  useEffect(() => {
    if (!crypto1 || !timeframe) {
      setDataRange({ start: null, end: null });
      return;
    }
    const assets = principle === "pairs_trading" && crypto2 ? [crypto1, crypto2] : [crypto1];
    let cancelled = false;

    Promise.all(assets.map((asset) =>
      apiFetch(`${BASE_URL}/market-data/${asset}/range?timeframe=${timeframe}`).then((response) => response.json())
    ))
      .then((ranges) => {
        if (cancelled) return;
        if (!ranges.every((range) => range.start_date && range.end_date)) {
          setDataRange({ start: null, end: null });
          return;
        }
        const start = Math.max(...ranges.map((range) => new Date(range.start_date).getTime()));
        const end = Math.min(...ranges.map((range) => new Date(range.end_date).getTime()));
        setDataRange(start < end
          ? { start: new Date(start).toISOString(), end: new Date(end).toISOString() }
          : { start: null, end: null });
      })
      .catch(() => {
        if (!cancelled) setDataRange({ start: null, end: null });
      });

    return () => {
      cancelled = true;
    };
  }, [crypto1, crypto2, principle, timeframe]);

  function handleEditStrategy() {
    setSelectedStrategyId("");
    setPendingRouteBacktest(false);
    processedRouteRef.current = "";

    clearContextualError();

    navigate("/workspace/edit", {
      replace: true
    });
  }

  function formatHistoryDate(value) {
    if (!value) return "-";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return String(value);
    }

    return date.toLocaleString();
  }

  function getHistoryMetrics(run) {
    return run.result_snapshot?.combined?.metrics || {};
  }

  function formatHistoryReturn(run) {
    const metrics = getHistoryMetrics(run);
    const value = Number(metrics.total_return);
    if (!Number.isFinite(value)) return "N/A";

    return `${value >= 0 ? "+" : ""}${formatCurrency(value)}`;
  }

  function getHistoryTradeCount(run) {
    const trades = run.result_snapshot?.combined?.trades;
    return Array.isArray(trades) ? trades.length : null;
  }

  // Compute Full Data Dates for Train/Test Splits
  const computedDates = useMemo(() => {
    if (!dataRange.start || !dataRange.end || !datasetStartDate) return null;
    const dbStartTs = new Date(dataRange.start).getTime();
    // Backtests stop at BACKTEST_DATA_END (data gap after it, see backend).
    const dbEndTs = Math.min(
      new Date(dataRange.end).getTime(),
      new Date(`${BACKTEST_DATA_END}T00:00:00Z`).getTime()
    );
    const userStartTs = new Date(datasetStartDate).getTime();
    const startTs = Math.max(dbStartTs, userStartTs);
    const endTs = dbEndTs;

    if (startTs >= endTs) return null;
    const splitTs = startTs + (endTs - startTs) * (trainSplit / 100);
    return {
      trainStart: new Date(startTs).toISOString().split("T")[0],
      trainEnd: new Date(splitTs).toISOString().split("T")[0],
      testStart: new Date(splitTs).toISOString().split("T")[0],
      testEnd: new Date(endTs).toISOString().split("T")[0]
    };
  }, [dataRange, trainSplit, datasetStartDate]);

  // Focus Trade Lifecycle Observer
  useEffect(() => {
    if (!focusedTrade || !combinedResult?.trades) {
      setFocusedTradeCycle(null);
      return;
    }

    const trades = combinedResult.trades;
    const idx = trades.findIndex(t => t === focusedTrade);
    if (idx === -1) return;

    let entry = null;
    let exit = null;
    const isEntry = ['buy', 'long', 'short'].includes(focusedTrade.action);

    if (isEntry) {
      entry = focusedTrade;
      for (let i = idx + 1; i < trades.length; i++) {
        if (['sell', 'exit'].includes(trades[i].action)) {
          exit = trades[i];
          break;
        }
      }
    } else {
      exit = focusedTrade;
      for (let i = idx - 1; i >= 0; i--) {
        if (['buy', 'long', 'short'].includes(trades[i].action)) {
          entry = trades[i];
          break;
        }
      }
    }

    const data = combinedResult.data || [];
    const entryCandle = entry ? data.find(d => d.timestamp === entry.timestamp) : null;
    const exitCandle = exit ? data.find(d => d.timestamp === exit.timestamp) : null;

    setFocusedTradeCycle({ entry, exit, entryCandle, exitCandle });

  }, [focusedTrade, combinedResult]);

  const tradeFocus = useMemo(() => {
    const symbolOf = (id, fallback) =>
      currencies.find((c) => String(c.id) === String(id))?.symbol || fallback;
    return buildTradeFocus(
      focusedTrade,
      combinedResult?.trades,
      principle === "pairs_trading",
      symbolOf(crypto1, "Asset A"),
      symbolOf(crypto2, "Asset B")
    );
  }, [focusedTrade, combinedResult, principle, currencies, crypto1, crypto2]);

  const previewTimes = useMemo(() => candleTimesFromData(previewResult?.data), [previewResult]);
  const focusInPreview = Boolean(tradeFocus) && snapToCandleTime(previewTimes, tradeFocus.timestamp) !== null;
  const tradeWindowReady = Boolean(tradeFocus) && tradeWindow.key === tradeFocus.key;
  const showTradeWindow = Boolean(tradeFocus) && !focusInPreview && tradeWindowReady && Boolean(tradeWindow.result);
  const loadingTradeWindow = Boolean(tradeFocus) && !focusInPreview && !tradeWindowReady;
  const previewChartResult = showTradeWindow ? tradeWindow.result : previewResult;

  // A trade clicked in the trade log is shown in the price chart of step 02.
  // When the preview does not contain it, the candles around the trade are
  // loaded and shown instead until the selection is cleared.
  useEffect(() => {
    if (!tradeFocus || focusInPreview) return undefined;

    const focus = tradeFocus;
    let cancelled = false;
    document.getElementById("preview-chart-card")?.scrollIntoView({ behavior: "smooth", block: "start" });

    async function loadTradeWindow() {
      try {
        const chartTimeframe = combinedResult?.timeframe || timeframe;
        const padDays = TRADE_WINDOW_DAYS[chartTimeframe] ?? 10;
        const center = new Date(focus.timestamp).getTime();
        if (!Number.isFinite(center)) throw new Error("This trade has no valid date.");
        const dateAt = (offsetDays) => new Date(center + offsetDays * DAY_MS).toISOString().slice(0, 10);

        const response = await apiFetch(`${BASE_URL}/strategies/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            crypto1: Number(combinedResult?.crypto1 ?? crypto1),
            crypto2: principle === "pairs_trading" ? Number(combinedResult?.crypto2 ?? crypto2) : null,
            timeframe: chartTimeframe,
            start_date: dateAt(-padDays),
            end_date: dateAt(padDays + 1),
            principle: combinedResult?.principle || principle,
            parameters: parameterValues,
            position_sizing: positionSizing,
            initial_capital: Number(settings.initialCapital ?? 10000),
            maker_fee: Number((settings.makerFee ?? DEFAULT_MAKER_FEE) / 100),
            taker_fee: Number((settings.takerFee ?? DEFAULT_TAKER_FEE) / 100),
            slippage_rate: Number((settings.slippage ?? 0) / 100)
          })
        });
        const responseText = await response.text();
        if (!response.ok) throw new Error(responseText || "Could not load the candles around this trade.");
        if (!cancelled) setTradeWindow({ key: focus.key, result: JSON.parse(responseText), error: "" });
      } catch (err) {
        if (!cancelled) {
          setTradeWindow({ key: focus.key, result: null, error: err.message || "Could not load the candles around this trade." });
        }
      }
    }

    loadTradeWindow();
    return () => {
      cancelled = true;
    };
    // Only reload for another trade; the request uses the current settings.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tradeFocus, focusInPreview]);

  async function fetchSavedStrategies() {
    setLoadingStrategies(true);
    clearContextualError();
    try {
      const response = await apiFetch(`${BASE_URL}/strategies/get`);
      const responseText = await response.text();
      if (!response.ok) throw new Error(responseText || "Could not load saved strategies.");
      const data = JSON.parse(responseText);
      setSavedStrategies(Array.isArray(data) ? data : []);
    } catch (error) {
      showContextualError(error.message || "Could not load saved strategies.", "selection");
    } finally {
      setLoadingStrategies(false);
    }
  }

  async function fetchBacktestHistory() {
    if (!selectedStrategyId) {
      setBacktestHistory([]);
      return;
    }

    setLoadingHistory(true);

    try {
      const response = await apiFetch(
        `${BASE_URL}/backtests/history?strategy_id=${selectedStrategyId}`
      );

      const responseText = await response.text();

      if (!response.ok) {
        throw new Error(responseText || "Could not load backtest history.");
      }

      const data = JSON.parse(responseText);
      setBacktestHistory(Array.isArray(data) ? data : []);
    } catch (error) {
      showContextualError(error.message || "Could not load backtest history.", "backtest");
    } finally {
      setLoadingHistory(false);
    }
  }

  useEffect(() => {
    if (selectedStrategyId) {
      fetchBacktestHistory();
    } else {
      setBacktestHistory([]);
    }
  }, [selectedStrategyId]);

  async function handleRestoreBacktestRun(backtestId) {
    setLoadingHistory(true);
    clearContextualError();

    try {
      const response = await apiFetch(
        `${BASE_URL}/backtests/history/${backtestId}`
      );

      const responseText = await response.text();

      if (!response.ok) {
        throw new Error(responseText || "Could not load the selected backtest.");
      }

      const run = JSON.parse(responseText);
      const snapshot = run.result_snapshot || {};

      if (!snapshot.combined) {
        throw new Error(
          "This saved run does not contain complete backtest results."
        );
      }

      // Load the strategy configuration first, if necessary.
      if (String(run.strategy_id) !== String(selectedStrategyId)) {
        await handleStrategySelection(String(run.strategy_id));
      }

      // Restore the saved results after strategy selection has completed.
      setSelectedHistoryRunId(run.id);
      setTrainResult(snapshot.training || null);
      setTestResult(snapshot.testing || null);
      setCombinedResult(snapshot.combined);

      setBnhReturnPct(0);
      setBnhReturnAbs(0);

      setFocusedTrade(null);
      setFocusedTradeCycle(null);

      setActiveView("overview");
      setDataTab("combined");

      if (run.position_sizing) {
        setPositionSizing(run.position_sizing);
      }

      if (run.position_allocation != null) {
        setPositionAllocation(Number(run.position_allocation) * 100);
      }

      setHasUnsavedChanges(false);

      // Scroll to the restored results.
      setTimeout(() => {
        document.getElementById("backtest-results-anchor")?.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
      }, 100);

    } catch (error) {
      showContextualError(error.message || "Could not restore backtest run.", "backtest");
    } finally {
      setLoadingHistory(false);
    }
  }

  async function handleStrategySelection(strategyId) {
    setSelectedStrategyId(strategyId);
    setSelectedHistoryRunId(null);
    setTrainResult(null);
    setTestResult(null);
    setCombinedResult(null);
    setFocusedTrade(null);
    setFocusedTradeCycle(null);
    setPreviewResult(null);
    clearContextualError();
    if (!strategyId) {
      setStrategyName("");
      setSavedTitle("");
      setPrinciple("");
      setCrypto1("");
      setCrypto2("");
      setTimeframe("");
      setParameters([]);
      setParameterValues({});
      setHasUnsavedChanges(false);
      return;
    }
    const strategy = savedStrategies.find((item) => String(item.id) === String(strategyId));
    if (!strategy) {
      showContextualError("Could not find the selected strategy.", "selection");
      return;
    }
    setStrategyName(strategy.title || "");
    setSavedTitle(strategy.title || "");
    setCrypto1(strategy.crypto1 ? String(strategy.crypto1) : "");
    setCrypto2(strategy.crypto2 ? String(strategy.crypto2) : "");
    setTimeframe(strategy.timeframe || "");
    setDatasetStartDate(strategy.start_date ? String(strategy.start_date).substring(0, 10) : "2016-01-01");
    setTrainSplit(strategy.split || 50);
    setPositionSizing(strategy.position_sizing || settings.positionSizing || "fixed");
    setPositionAllocation(
      strategy.position_allocation != null
        ? Math.round(Number(strategy.position_allocation) * 10000) / 100
        : 100
    );

    if (strategy.principle) {
      await loadPrincipleForExistingStrategy(strategy.principle, strategy.parameters || {});
    } else {
      setPrinciple("");
      setParameters([]);
      setParameterValues({});
    }

    setHasUnsavedChanges(false);
  }

  async function loadPrincipleForExistingStrategy(selectedPrinciple, existingValues) {
    setPrinciple(selectedPrinciple);
    try {
      const response = await apiFetch(`${BASE_URL}/strategies/${selectedPrinciple}/parameters`);
      const responseText = await response.text();
      if (!response.ok) throw new Error(responseText || "Could not load strategy parameters.");
      const data = JSON.parse(responseText);
      setParameters(data);
      const values = {};
      data.forEach((parameter) => { values[parameter.name] = parameter.default; });
      Object.entries(existingValues || {}).forEach(([name, value]) => { values[name] = value; });
      setParameterValues(values);
    } catch (error) {
      setParameters([]);
      setParameterValues({});
      showContextualError(error.message || "Could not load strategy parameters.", "configuration");
    }
  }

  async function handlePrincipleChange(selectedPrinciple) {
    setPrinciple(selectedPrinciple);
    setPreviewResult(null);
    clearContextualError();
    setHasUnsavedChanges(true);
    if (!selectedPrinciple) {
      setParameters([]);
      setParameterValues({});
      return;
    }
    await fetchStrategyParameters(selectedPrinciple);
    // Saved once the new principle's default parameters are loaded.
    markSettingsChanged();
  }

  async function fetchStrategyParameters(selectedPrinciple) {
    try {
      const response = await apiFetch(`${BASE_URL}/strategies/${selectedPrinciple}/parameters`);
      const responseText = await response.text();
      if (!response.ok) throw new Error(responseText || "Could not load strategy parameters.");
      const data = JSON.parse(responseText);
      setParameters(data);
      const defaults = {};
      data.forEach((parameter) => { defaults[parameter.name] = parameter.default; });
      setParameterValues(defaults);
    } catch (error) {
      setParameters([]);
      setParameterValues({});
      showContextualError(error.message || "Could not load strategy parameters.", "configuration");
    }
  }

  function handleParameterChange(name, value) {
    setParameterValues((previous) => ({ ...previous, [name]: value }));
    markSettingsChanged();
  }

  function validatePreviewConfiguration(context = "configuration") {
    if (!principle) { showContextualError("Please select a strategy principle.", context); return false; }
    if (!crypto1) { showContextualError("Please select a cryptocurrency.", context); return false; }
    if (principle === "pairs_trading" && !crypto2) { showContextualError("Pairs Trading requires two cryptocurrencies.", context); return false; }
    if (principle === "pairs_trading" && crypto1 === crypto2) { showContextualError("Please select two different cryptocurrencies.", context); return false; }
    if (!timeframe) { showContextualError("Please select a candle timeframe.", context); return false; }
    if (!computedDates) { showContextualError("Market data date range is invalid or unavailable.", context); return false; }
    return true;
  }

  async function handlePreviewStrategy() {
    if (!validatePreviewConfiguration()) return;
    const ready = await fetchPreview();
    if (ready) {
      setTimeout(() => navigateToStep("step-preview"), 100);
    }
  }

  const savesAsNew = Boolean(selectedStrategyId) && strategyName.trim() !== savedTitle;

  async function handleSaveStrategy(context = "configuration") {
    setSaveContext(context);
    if (!validatePreviewConfiguration(context)) return;
    if (!strategyName.trim()) {
      showContextualError("Please enter a title for your strategy before saving.", context);
      return;
    }

    // A changed title on a saved strategy: let the user choose rename or copy.
    if (savesAsNew) {
      setShowRenameChoice(true);
      return;
    }

    await saveAndPreview("update", context);
  }

  async function saveAndPreview(saveMode, context = saveContext) {
    setShowRenameChoice(false);
    const saved = await fetchSave(saveMode, context);
    if (saved) {
      await fetchPreview();
    }
  }

  async function fetchPreview() {
    setLoading(true);
    clearContextualError();
    setPreviewSuccess(false);
    try {
      const requestBody = {
        crypto1: Number(crypto1),
        crypto2: principle === "pairs_trading" ? Number(crypto2) : null,
        timeframe,
        start_date: computedDates.trainStart,
        end_date: computedDates.trainEnd,
        principle,
        parameters: parameterValues,
        position_sizing: settings.positionSizing || "fixed",
        initial_capital: Number(settings.initialCapital ?? 10000),
        maker_fee: Number((settings.makerFee ?? DEFAULT_MAKER_FEE) / 100),
        taker_fee: Number((settings.takerFee ?? DEFAULT_TAKER_FEE) / 100),
        slippage_rate: Number((settings.slippage ?? 0) / 100)
      };
      const response = await apiFetch(`${BASE_URL}/strategies/preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody)
      });
      const responseText = await response.text();
      if (!response.ok) throw new Error(responseText || "Could not update strategy preview.");
      setPreviewResult(JSON.parse(responseText));

      setPreviewSuccess(true);
      setTimeout(() => setPreviewSuccess(false), 4000);
      return true;
    } catch (error) {
      showContextualError(error.message || "Could not update strategy preview.", "preview");
      return false;
    } finally {
      setLoading(false);
    }
  }


  async function fetchSave(saveMode = "update", context = "configuration") {
    setIsSaving(true);
    setSaveSuccess(false);
    clearContextualError();
    const versionAtStart = changeVersionRef.current;

    try {
      const title = strategyName.trim();
      const updatesExisting = Boolean(selectedStrategyId) && saveMode !== "copy";
      const requestBody = {
        title,
        crypto1: Number(crypto1),
        crypto2: principle === "pairs_trading" ? Number(crypto2) : null,
        timeframe,
        principle,
        start_date: datasetStartDate,
        split: trainSplit,
        parameters: parameterValues,
        position_sizing: positionSizing,
        position_allocation: Number(positionAllocation) / 100
      };

      const url =
        updatesExisting
          ? `${BASE_URL}/strategies/edit/${selectedStrategyId}`
          : `${BASE_URL}/strategies/create`;

      const response = await apiFetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(requestBody)
      });

      const responseText = await response.text();

      if (!response.ok) {
        throw new Error(
          responseText || "Could not save strategy."
        );
      }

      setSaveSuccess(true);
      if (changeVersionRef.current === versionAtStart) {
        setHasUnsavedChanges(false);
      }
      setSavedTitle(title);

      // A new strategy becomes the selected one, so the next save updates it
      // instead of creating another copy.
      if (!updatesExisting) {
        try {
          const newStrategy = JSON.parse(responseText);

          if (newStrategy?.id) {
            setSelectedStrategyId(String(newStrategy.id));

            // Keep the URL on the new strategy without reloading the workspace.
            if (builderMode === "edit") {
              processedRouteRef.current = `${newStrategy.id}--false`;
              setSearchParams({ strategy_id: String(newStrategy.id) }, { replace: true });
            }
          }
        } catch (parseError) {
          console.error(
            "Could not parse the new strategy ID.",
            parseError
          );
        }
      }

      // Refresh the saved strategy list.
      if (onStrategiesChanged) {
        await onStrategiesChanged();
      }

      await fetchSavedStrategies();

      setTimeout(() => setSaveSuccess(false), 4000);

      return true;

    } catch (error) {
      showContextualError(
        error.message || "Could not save strategy.",
        context
      );

      return false;

    } finally {
      setIsSaving(false);
    }
  }

  // Asks the backend whether the strategy can be deleted (for example no
  // paper or live session still runs it) before showing the confirmation.
  async function handleRequestDeleteStrategy() {
    if (!selectedStrategyId || isCheckingDelete) return;

    setIsCheckingDelete(true);
    setDeleteStrategyName(strategyName.trim());

    try {
      const response = await apiFetch(
        `${BASE_URL}/strategies/delete-check/${selectedStrategyId}`
      );

      if (response.ok) {
        const body = await response.json();

        if (body && body.deletable === false) {
          setDeleteBlockedReason(
            body.reason || "This strategy cannot be deleted."
          );
          return;
        }
      }
    } catch {
      // The delete itself checks again, so fall through to the confirmation.
    } finally {
      setIsCheckingDelete(false);
    }

    setShowDeleteConfirmation(true);
  }

  async function handleDeleteStrategy() {
    if (!selectedStrategyId || isDeleting) return;

    setIsDeleting(true);
    clearContextualError();
    setCriticalError("");
    setDeleteStrategyName("");

    try {
      const response = await apiFetch(
        `${BASE_URL}/strategies/delete/${selectedStrategyId}`,
        {
          method: "POST"
        }
      );

      const responseText = await response.text();

      if (!response.ok) {
        let message = responseText;
        try {
          const detail = JSON.parse(responseText)?.detail;
          if (typeof detail === "string" && detail) message = detail;
        } catch {
          // Not JSON: show the text as it is.
        }
        throw new Error(message || "Could not delete the strategy.");
      }

      // Close the confirmation modal immediately after successful deletion.
      setShowDeleteConfirmation(false);
      setCriticalError("");

      // Remove the deleted strategy from the local list.
      setSavedStrategies((previous) =>
        previous.filter(
          (strategy) => String(strategy.id) !== String(selectedStrategyId)
        )
      );

      // Clear the selected strategy and its configuration.
      setSelectedStrategyId("");
      setStrategyName("");
      setPrinciple("");
      setCrypto1("");
      setCrypto2("");
      setTimeframe("");
      setDatasetStartDate("2016-01-01");
      setTrainSplit(50);
      setDataRange({ start: null, end: null });

      setParameters([]);
      setParameterValues({});
      setPreviewResult(null);

      // Clear backtest results and history.
      setTrainResult(null);
      setTestResult(null);
      setCombinedResult(null);
      setBacktestHistory([]);
      setSelectedHistoryRunId(null);

      setFocusedTrade(null);
      setFocusedTradeCycle(null);

      setBnhReturnPct(0);
      setBnhReturnAbs(0);

      setHasUnsavedChanges(false);
      setActiveView("overview");
      setDataTab("combined");

      // Refresh the homepage strategy list.
      if (onStrategiesChanged) {
        await onStrategiesChanged();
      }

      // Return to the strategy selection screen.
      processedRouteRef.current = "";
      setPendingRouteBacktest(false);

      navigate("/", { replace: true });

    } catch (error) {
      setShowDeleteConfirmation(false);
      setCriticalError(
        error.message || "Could not delete the strategy."
      );
    } finally {
      setIsDeleting(false);
    }
  }

  // Handle Full Backtest Request
  async function handleRunBacktest() {
    if (!validatePreviewConfiguration("backtest")) return;

    if (!selectedStrategyId || hasUnsavedChanges) {
      setCriticalError("Your strategy has unsaved changes. Please save it before running a backtest.");
      return;
    }

    setLoading(true);
    setIsBacktesting(true);
    setCriticalError("");
    clearContextualError();
    setActiveView("overview");
    setFocusedTrade(null);

    try {
      const initialCap = Number(settings.initialCapital ?? 10000);
      const requestBody = {
        strategy_id: Number(selectedStrategyId),
        crypto1: Number(crypto1),
        crypto2: principle === "pairs_trading" ? Number(crypto2) : null,
        timeframe,
        train_start_date: computedDates.trainStart,
        train_end_date: computedDates.trainEnd,
        test_start_date: computedDates.testStart,
        test_end_date: computedDates.testEnd,
        position_sizing: positionSizing,
        position_allocation: Number(positionAllocation) / 100,
        initial_capital: initialCap,
        maker_fee: Number((settings.makerFee ?? DEFAULT_MAKER_FEE) / 100),
        taker_fee: Number((settings.takerFee ?? DEFAULT_TAKER_FEE) / 100),
        slippage_rate: Number((settings.slippage ?? 0) / 100)
      };

      const response = await apiFetch(`${BASE_URL}/backtests`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody)
      });

      const responseText = await response.text();
      if (!response.ok) throw new Error(responseText || "Failed to run backtest.");
      const result = JSON.parse(responseText);

      setTrainResult(result.training);
      setTestResult(result.testing);
      setCombinedResult(result.combined);
      setSelectedHistoryRunId(null);

      let bnhPct = 0;
      let bnhAbs = 0;
      const eqCurve = result.combined?.equity_curve || [];
      if (eqCurve.length > 0) {
        const first = eqCurve[0];
        const last = eqCurve[eqCurve.length - 1];
        if (first.price_a !== undefined) {
          const qtyA = (initialCap / 2) / first.price_a;
          const qtyB = (initialCap / 2) / first.price_b;
          const finalVal = (qtyA * last.price_a) + (qtyB * last.price_b);
          bnhPct = ((finalVal / initialCap) - 1) * 100;
          bnhAbs = finalVal - initialCap;
        } else if (first.price !== undefined) {
          bnhPct = ((last.price / first.price) - 1) * 100;
          bnhAbs = (initialCap * (last.price / first.price)) - initialCap;
        }
      }

      setBnhReturnPct(bnhPct);
      setBnhReturnAbs(bnhAbs);

      // Smooth scroll to results
      await fetchBacktestHistory();
      setTimeout(() => {
        document.getElementById("backtest-results-anchor")?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 150);

    } catch (error) {
      showContextualError(error.message || "Failed to run backtest.", "backtest");
    } finally {
      setLoading(false);
      setIsBacktesting(false);
    }
  }

  // Handle actions requested through URL query parameters.
  useEffect(() => {
    if (!savedStrategies.length) return;

    const strategyId = searchParams.get("strategy_id");
    const backtestId = searchParams.get("backtest_id");
    const shouldRunBacktest = searchParams.get("run_backtest") === "true";

    if (!strategyId) return;

    const routeKey = `${strategyId}-${backtestId || ""}-${shouldRunBacktest}`;

    if (processedRouteRef.current === routeKey) return;

    const strategyExists = savedStrategies.some(
      (strategy) => String(strategy.id) === String(strategyId)
    );

    if (!strategyExists) {
      showContextualError("The requested strategy could not be found.", "selection");
      return;
    }

    processedRouteRef.current = routeKey;

    async function processRouteAction() {
      clearContextualError();

      await handleStrategySelection(String(strategyId));

      if (backtestId) {
        await handleRestoreBacktestRun(backtestId);
      } else if (shouldRunBacktest) {
        setPendingRouteBacktest(true);
      }
    }

    processRouteAction();
  }, [savedStrategies, searchParams]);

  useEffect(() => {
    if (!pendingRouteBacktest || !selectedStrategyId || !computedDates) {
      return;
    }

    setPendingRouteBacktest(false);
    handleRunBacktest();
  }, [pendingRouteBacktest, selectedStrategyId, computedDates]);

  // Render Inline Focused Trade
  const renderTradeDetails = () => {
    if (!focusedTradeCycle) return null;
    const { entry, exit, entryCandle, exitCandle } = focusedTradeCycle;
    const isPairs = principle === "pairs_trading";
    const selectedCrypto1 = currencies.find(c => String(c.id) === String(crypto1));
    const selectedCrypto2 = currencies.find(c => String(c.id) === String(crypto2));
    const symA = selectedCrypto1?.symbol || "Asset A";
    const symB = selectedCrypto2?.symbol || "Asset B";

    const isOpen = !exit;
    const netPnl = exit?.pnl || 0;
    const fees = (entry?.fees || 0) + (exit?.fees || 0);
    const grossPnl = netPnl + fees;
    const isProfitable = netPnl >= 0;

    let statusText = "Open";
    let statusClass = "trade-status-open";
    if (!isOpen) {
      statusText = isProfitable ? "Closed · Profitable" : "Closed · Loss";
      statusClass = isProfitable ? "trade-status-profit" : "trade-status-loss";
    }

    const formatPrice = (trade) => {
      if (!trade) return "-";
      if (isPairs) return `${symA}: ${sign}${trade.price?.toFixed(4)} \n ${symB}: ${sign}${trade.price_b?.toFixed(4)}`;
      return `${sign}${trade.price?.toFixed(4)}`;
    };

    const formatDateTime = (ts) => {
      const d = new Date(ts);
      return d.toISOString().split('T')[0] + ' ' + d.toTimeString().substring(0, 5);
    };

    const calcDuration = (start, end) => {
      const ms = new Date(end).getTime() - new Date(start).getTime();
      const totalHours = Math.floor(ms / (1000 * 60 * 60));
      const days = Math.floor(totalHours / 24);
      const hours = totalHours % 24;
      if (days > 0) return `${days}d ${hours}h`;
      if (hours > 0) return `${hours}h`;
      return `${Math.floor(ms / (1000 * 60))}m`;
    };

    const entryDate = entry ? formatDateTime(entry.timestamp) : "-";
    const exitDate = exit ? formatDateTime(exit.timestamp) : "-";
    const holdingTime = entry && exit ? calcDuration(entry.timestamp, exit.timestamp) : "-";

    const formatReason = (reason) => {
      const mapping = { target: "Target Reversion", stop: "Stop Loss Hit", stop_loss: "Stop Loss Hit", time: "Time Limit Reached", force_close: "System Force Close", rule: "Rule Condition Met" };
      return mapping[reason] || reason || "Standard Exit Signal";
    };

    const knownIndicators = ['bb_upper', 'bb_middle', 'bb_lower', 'rsi', 'z_score', 'macd', 'macd_signal', 'adx', 'trend_sma', 'vwap', 'rolling_correlation'];
    const renderIndicators = (candle) => {
      if (!candle) return null;
      const found = knownIndicators.filter(k => candle[k] !== undefined && candle[k] !== null);
      if (found.length === 0) return null;
      return (
        <div className="trade-indicator-pills">
          {found.map(k => (
            <span key={k} className="trade-indicator-pill">
              {k.replace(/_/g, ' ').toUpperCase()}: {Number(candle[k]).toFixed(4)}
            </span>
          ))}
        </div>
      );
    };

    return (
      <div className="sf-card trade-details-card">
        <div className="trade-details-header">
          <h3>Trade Breakdown</h3>
          <span className={`sf-pill ${statusClass}`}>{statusText}</span>
        </div>
        <div className="trade-details-grid">
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Direction</span>
            <span className="trade-metric-value" style={{ textTransform: 'capitalize' }}>{entry?.action || "Unknown"}</span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Entry Date</span>
            <span className="trade-metric-value">{entryDate}</span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Exit Date</span>
            <span className="trade-metric-value">{!isOpen ? exitDate : "Pending"}</span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Holding Time</span>
            <span className="trade-metric-value">{holdingTime}</span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Gross P&L</span>
            <span className={`trade-metric-value ${!isOpen ? (grossPnl >= 0 ? 'text-positive' : 'text-negative') : ''}`}>
              {!isOpen ? `${grossPnl >= 0 ? '+' : ''}${sign}${grossPnl.toFixed(2)}` : "-"}
            </span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Total Fees</span>
            <span className="trade-metric-value sf-text-muted">{sign}{fees.toFixed(2)}</span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Net P&L</span>
            <span className={`trade-metric-value ${!isOpen ? (netPnl >= 0 ? 'text-positive' : 'text-negative') : ''}`}>
              {!isOpen ? `${netPnl >= 0 ? '+' : ''}${sign}${netPnl.toFixed(2)}` : "-"}
            </span>
          </div>
          <div className="trade-metric-group">
            <span className="sf-label trade-metric-label">Execution</span>
            <span className="trade-metric-value">Market</span>
          </div>
        </div>
        <div className="trade-context-container">
          <div className="trade-context-block">
            <h4>Entry Context</h4>
            <p style={{ whiteSpace: "pre-line" }}>Executed standard {entry?.action} entry signal.<br />{formatPrice(entry)}</p>
            {renderIndicators(entryCandle)}
          </div>
          {!isOpen && (
            <div className="trade-context-block">
              <h4>Exit Context</h4>
              <p style={{ whiteSpace: "pre-line" }}>{formatReason(exit?.exit_reason)}.<br />{formatPrice(exit)}</p>
              {renderIndicators(exitCandle)}
            </div>
          )}
        </div>
      </div>
    );
  };


  const selectedPrinciple = principles.find((item) => item.key === principle);
  const isPairsTrading = principle === "pairs_trading";

  const canPreview = Boolean(
    principle &&
    crypto1 &&
    timeframe &&
    computedDates &&
    (principle !== "pairs_trading" || (crypto2 && crypto1 !== crypto2))
  );

  const canRunBacktest = Boolean(
    selectedStrategyId && canPreview && !hasUnsavedChanges
  );

  // Saves a settings change without the Save button. Title changes are left
  // to the Save button, because a new title asks whether to rename or copy.
  autoSaveRef.current = () => {
    if (!hasUnsavedChanges || isSaving || !canPreview) return;
    if (!strategyName.trim() || savesAsNew) return;
    fetchSave("update", "configuration");
  };

  useEffect(() => {
    if (!settingsVersion || isSaving) return undefined;
    const timer = setTimeout(() => autoSaveRef.current?.(), AUTOSAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [settingsVersion, isSaving]);

  const navigateToStep = (id) => {
    document.getElementById(id)?.scrollIntoView({
      behavior: "smooth",
      block: "start"
    });
  };

  const selectedCrypto = currencies.find(
    c => String(c.id) === String(crypto1)
  );

  const selectedCrypto2 = currencies.find(
    c => String(c.id) === String(crypto2)
  );

  const formatCurrency = (value) => {
    const number = Number(value || 0);
    const amount = Math.abs(number).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
    return `${number < 0 ? "-" : ""}${sign}${amount}`;
  };

  return (
    <>

      <ErrorModal
        type={showDeleteConfirmation ? "confirm" : "error"}
        title={
          showDeleteConfirmation
            ? "Delete strategy?"
            : deleteBlockedReason
              ? `"${deleteStrategyName || strategyName || "Untitled strategy"}" cannot be deleted`
              : "Something went wrong"
        }
        message={
          showDeleteConfirmation
            ? `Are you sure you want to delete "${deleteStrategyName || strategyName || "Untitled strategy"}"? This action cannot be undone.`
            : deleteBlockedReason || criticalError
        }
        confirmText="Delete Strategy"
        cancelText="Cancel"
        onConfirm={handleDeleteStrategy}
        onClose={() => {
          setShowDeleteConfirmation(false);
          setDeleteBlockedReason("");
          setCriticalError("");
        }}
        isLoading={isDeleting}
      />

      {showRenameChoice && (
        <div
          className="sf-modal-backdrop"
          onClick={isSaving ? undefined : () => setShowRenameChoice(false)}
        >
          <div
            className="sf-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="rename-choice-title"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="rename-choice-title">Rename or save a copy?</h2>
            <p>
              You changed the title from "{savedTitle}" to "{strategyName.trim()}".
              Rename this strategy, or save the changes as a new copy and keep "{savedTitle}" as it was?
            </p>

            <div className="sf-modal__actions">
              <button
                type="button"
                className="sf-button sf-button--secondary"
                onClick={() => saveAndPreview("copy")}
                disabled={isSaving}
              >
                Save as copy
              </button>
              <button
                type="button"
                className="sf-button sf-button--primary"
                onClick={() => saveAndPreview("update")}
                disabled={isSaving}
              >
                Rename strategy
              </button>
            </div>

            <button
              type="button"
              className="sf-modal__dismiss"
              onClick={() => setShowRenameChoice(false)}
              disabled={isSaving}
              aria-label="Close modal"
            >
              ×
            </button>
          </div>
        </div>
      )}

      {builderMode === "edit" && !selectedStrategyId && (
        <section className="strategy-selection">
          <div className="sf-card strategy-selection-card">
            <h2>Edit Existing Strategy</h2>
            <p>Select a saved strategy to load its configuration.</p>

            {error && errorContext === "selection" && (
              <div className="sf-alert sf-alert--error" role="alert">{error}</div>
            )}

            <div className="form-group">
              <label htmlFor="existing-strategy">Select Strategy</label>

              <select
                id="existing-strategy"
                value={selectedStrategyId}
                onChange={(e) => handleStrategySelection(e.target.value)}
                disabled={loadingStrategies}
              >
                <option value="">
                  {loadingStrategies
                    ? "Loading strategies..."
                    : "Select a strategy..."}
                </option>

                {savedStrategies.map(strategy => (
                  <option key={strategy.id} value={strategy.id}>
                    {strategy.title}
                  </option>
                ))}
              </select>
            </div>

            {!loadingStrategies && savedStrategies.length === 0 && (
              <p>No saved strategies were found.</p>
            )}

            <button className="sf-button sf-button--secondary" onClick={onClose}>
              Back
            </button>
          </div>
        </section>
      )}

      {builderMode && (builderMode === "create" || selectedStrategyId) && (
        <div className="creator-page strategy-workspace">

          {/* WORKSPACE HEADER */}

          <div className="workspace-heading">
            <div>
              <h1>Strategy workspace</h1>
              <p>
                Create, preview, backtest and refine one continuous workspace.
              </p>
            </div>
          </div>

          {/* WORKFLOW STEPPER */}

          <nav className="workflow-stepper">
            {[
              { id: "step-configure", number: "01", title: "Create & configure", text: "Choose your principle, asset and indicators.", color: "sf-step--build" },
              { id: "step-preview", number: "02", title: "Preview signals", text: "Inspect price overlays and entry signals.", color: "sf-step--preview" },
              { id: "step-backtest", number: "03", title: "Run backtest", text: "Test performance on historical data.", color: "sf-step--backtest" },
              { id: "step-review", number: "04", title: "Review & refine", text: "Review risk, adjust parameters and rerun.", color: "sf-step--review" }
            ].map((step) => (
              <button
                key={step.id}
                className={`workflow-step ${step.color}`}
                onClick={() => navigateToStep(step.id)}
              >
                <span className="sf-step-number">{step.number}</span>
                <span className="workflow-step-copy">
                  <strong>{step.title}</strong>
                  <small>{step.text}</small>
                </span>
              </button>
            ))}
          </nav>

          <section
            id="step-configure"
            className="workspace-section configuration-section sf-step--build"
          >
            <div className="workspace-section-heading">
              <div className="sf-step-number sf-step--build">01</div>
              <div>
                <h2>Create & configure</h2>
                <p>
                  Define your logic and historical dataset. Load an existing
                  strategy or edit the configuration below.
                </p>
              </div>
              <span className="sf-pill sf-pill--step sf-step--build section-status">
                {hasUnsavedChanges ? "Unsaved changes" : "Configuration ready"}
              </span>
            </div>
            {error && errorContext === "configuration" && (
              <div className="sf-alert sf-alert--error" role="alert">{error}</div>
            )}
            <div className="sf-card workspace-card">

              <div className="configuration-card-heading">
                <div>
                  <h3>{strategyName || "New strategy"}</h3>
                  <span>
                    {selectedStrategyId ? "Saved strategy" : "New configuration"}
                  </span>
                </div>
                <div className="workspace-header-actions">
                  {saveSuccess && (
                    <span className="sf-pill sf-pill--saved">Strategy saved
                    </span>
                  )}

                  <button
                    className="sf-button sf-button--primary"
                    onClick={() => handleSaveStrategy("configuration")}
                    disabled={loading || isSaving}
                  >
                    {isSaving ? "Saving..." : "Save Strategy"}
                  </button>
                  <button
                    className="sf-button sf-button--secondary"
                    onClick={handleEditStrategy}
                    disabled={loadingStrategies}
                  >
                    Load existing
                  </button>
                  <button
                    type="button"
                    className="sf-button sf-button--danger-outline"
                    onClick={handleRequestDeleteStrategy}
                    disabled={loading || isSaving || isDeleting || isCheckingDelete || !selectedStrategyId}
                  >
                    {isCheckingDelete ? "Checking..." : "Delete Strategy"}
                  </button>
                </div>
              </div>

              <div className="configuration-grid">

                {/* BASIC INFO */}

                <div className="configuration-column">
                  <h4 className="sf-label configuration-column-title">Basic info</h4>

                  <div className="form-group">
                    <label htmlFor="title">Strategy Title</label>
                    <input
                      id="title"
                      type="text"
                      placeholder="e.g. Mean Reversion v2"
                      value={strategyName}
                      onChange={(e) => {
                        setStrategyName(e.target.value);
                        setHasUnsavedChanges(true);
                      }}
                    />
                  </div>

                  <PrincipleSelector
                    principles={principles}
                    value={principle}
                    onChange={handlePrincipleChange}
                  />
                </div>

                {/* ENVIRONMENT */}

                <div className="configuration-column">
                  <h4 className="sf-label configuration-column-title">Environment</h4>

                  {principle ? (
                    <>
                      <CryptoSelector
                        currencies={currencies}
                        crypto1={crypto1}
                        crypto2={crypto2}
                        onCrypto1Change={(v) => {
                          setCrypto1(v);
                          markSettingsChanged();
                        }}
                        onCrypto2Change={(v) => {
                          setCrypto2(v);
                          markSettingsChanged();
                        }}
                        isPair={isPairsTrading}
                      />

                      <TimeframeSelector
                        value={timeframe}
                        onChange={(v) => {
                          setTimeframe(v);
                          markSettingsChanged();
                        }}
                      />

                      {DIRECTION_PRINCIPLES.includes(principle) && (
                        <TradeDirectionSelector
                          value={parameterValues.trade_direction}
                          onChange={(v) => handleParameterChange("trade_direction", v)}
                        />
                      )}

                      <TimeRangeSelector
                        trainSplit={trainSplit}
                        onSplitChange={(v) => {
                          setTrainSplit(v);
                          markSettingsChanged();
                        }}
                        datasetStartDate={datasetStartDate}
                        onDatasetStartDateChange={(v) => {
                          setDatasetStartDate(v);
                          markSettingsChanged();
                        }}
                      />

                      {computedDates && (
                        <div className="data-split">
                          <span>
                            Available data: {computedDates.trainStart} – {computedDates.testEnd}
                          </span>
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="workspace-empty">
                      Select a strategy principle to configure the environment.
                    </div>
                  )}
                </div>

                {/* FEATURES & PARAMETERS */}

                <div className="configuration-column">
                  <h4 className="sf-label configuration-column-title">
                    Features & parameters
                  </h4>

                  {!principle ? (
                    <div className="workspace-empty">
                      Choose a principle to see compatible features.
                    </div>
                  ) : principle === "rule_based" ? (
                    <RuleBasedParameters
                      values={parameterValues}
                      onChange={handleParameterChange}
                    />
                  ) : parameters.length > 0 ? (
                    <div className="feature-configuration">

                      <StrategyParameters
                        parameters={parameters}
                        values={parameterValues}
                        onChange={handleParameterChange}
                        principle={principle}
                        principles={principles}
                      />
                    </div>
                  ) : (
                    <div className="workspace-empty">
                      Loading compatible features...
                    </div>
                  )}
                </div>

              </div>


              <div className="workspace-card-footer">
                <span>Next: preview your signals before running a historical test.</span>

                <button
                  className="sf-button sf-button--primary"
                  onClick={handlePreviewStrategy}
                  disabled={loading || isSaving}
                >
                  {loading && !isBacktesting ? "Generating preview..." : "Preview strategy"}
                </button>
              </div>
            </div>
          </section>

          <section
            id="step-preview"
            className="workspace-section sf-step--preview"
          >
            <div className="workspace-section-heading">
              <div className="sf-step-number sf-step--preview">02</div>
              <div>
                <h2>Preview signals</h2>
                <p>
                  Check where your configuration generates entry and exit
                  signals across the same historical window.
                </p>
              </div>

              {previewResult && (
                <span className="sf-pill sf-pill--step sf-step--preview section-status">
                  Preview updated
                </span>
              )}
            </div>

            <div className="sf-card workspace-card preview-logic-card">
              {previewResult ? (
                <>
                  <StrategyLogicSummary
                    principle={principle}
                    parameters={parameters}
                    values={parameterValues}
                    crypto1={crypto1}
                    crypto2={crypto2}
                    currencies={currencies}
                    startDate={computedDates?.trainStart}
                    endDate={computedDates?.trainEnd}
                  />
                </>
              ) : (
                <div className="workspace-empty">
                  <h3>Strategy logic</h3>
                  <p>
                    Configure your strategy above and select Preview Strategy
                    to generate the entry and exit logic.
                  </p>
                </div>
              )}
            </div>
            {error && errorContext === "preview" && (
              <div className="sf-alert sf-alert--error" role="alert">{error}</div>
            )}
            <div className="preview-chart-layout">
              {/* CHART */}
              <div className="sf-card workspace-card preview-chart-card" id="preview-chart-card">
                <div className="workspace-card-heading">
                  <div>
                    <h3>
                      {selectedPrinciple?.name || "Strategy"} –{" "}
                      {selectedCrypto?.symbol || "Selected asset"}
                      {isPairsTrading && selectedCrypto2
                        ? ` / ${selectedCrypto2.symbol}`
                        : ""}
                    </h3>
                    <p>Historical price development and generated signals (in-sample period only). <InfoTip label="About the preview" text={STRATEGY_TIPS.preview} /></p>
                  </div>
                </div>

                {loadingTradeWindow && (
                  <div className="sf-focusbar" role="status">
                    <span>Loading the candles around trade <b>{tradeFocus.title}</b>…</span>
                  </div>
                )}

                {tradeFocus && !focusInPreview && tradeWindowReady && tradeWindow.error && (
                  <div className="sf-focusbar" role="alert">
                    <span>Could not show trade <b>{tradeFocus.title}</b> in the price chart: {tradeWindow.error}</span>
                    <button type="button" className="sf-link sf-link--plain" onClick={() => setFocusedTrade(null)}>
                      Clear
                    </button>
                  </div>
                )}

                {previewChartResult ? (
                  <>
                    <StrategyChart
                      result={previewChartResult}
                      currencies={currencies}
                      startDate={showTradeWindow ? undefined : computedDates?.trainStart}
                      endDate={showTradeWindow ? undefined : computedDates?.trainEnd}
                      focusedTrade={tradeWindow.error && !focusInPreview ? null : tradeFocus}
                      onClearFocus={() => setFocusedTrade(null)}
                    />
                    {showTradeWindow ? (
                      <p className="preview-trade-window-note">
                        Showing the candles around trade {tradeFocus.title} from the backtest.
                        Clear the selection to return to the in-sample preview.
                      </p>
                    ) : (
                      <DataRangeSummary
                        startDate={computedDates?.trainStart}
                        endDate={computedDates?.trainEnd}
                      />
                    )}
                  </>
                ) : (
                  <div className="preview-placeholder">
                    <span>Chart preview</span>
                    <p>
                      Generate a strategy preview to display price overlays
                      and trading signals.
                    </p>
                  </div>
                )}
              </div>

              {/* RIGHT SIDEBAR */}
              <aside className="preview-sidebar">
                <div className="preview-sidebar-heading">
                  <span className="sf-label">Strategy overview</span>
                </div>

                <StrategySummary
                  result={previewResult}
                  currencies={currencies}
                  principle={selectedPrinciple}
                />

                <ChartLegend
                  principle={principle}
                  values={parameterValues}
                />
              </aside>
            </div>
          </section>

          <section
            id="step-backtest"
            className="workspace-section sf-step--backtest"
          >
            <div className="workspace-section-heading">
              <div className="sf-step-number sf-step--backtest">03</div>
              <div>
                <h2>Run backtest</h2>
                <p>
                  Evaluate your current configuration on historical data.
                  Historical results do not predict future performance.
                </p>
              </div>

              {combinedResult && (
                <span className="sf-pill sf-pill--step sf-step--backtest section-status">
                  Backtest completed
                </span>
              )}
            </div>

            <div className="sf-card workspace-card">

              <div className="backtest-panel-heading">
                <div>
                  <h3>Backtest configuration</h3>
                  <p>Adjust how positions are sized during the simulation.</p>
                </div>
                <span className="sf-pill sf-pill--step sf-step--backtest backtest-editable-tag">Editable</span>
              </div>

              <div className="backtest-configurable-grid">

                <div className="backtest-configurable-item">
                  <label htmlFor="position-sizing">Position sizing <InfoTip label="About position sizing" text={STRATEGY_TIPS.positionSizing} /></label>
                  <select
                    id="position-sizing"
                    value={positionSizing}
                    onChange={(e) => {
                      setPositionSizing(e.target.value);
                      markSettingsChanged();
                    }}
                  >
                    <option value="fixed">Fixed</option>
                    <option value="compounding">Compounding</option>
                  </select>
                  <small>
                    {positionSizing === "fixed"
                      ? "Uses the same position allocation for each trade."
                      : "Calculates position size using the available account balance."}
                  </small>
                </div>

                <div className="backtest-configurable-item">
                  <label htmlFor="position-allocation">
                    Position allocation (%)
                    <InfoTip label="About position allocation" text={STRATEGY_TIPS.positionAllocation} />
                  </label>
                  <input
                    id="position-allocation"
                    type="number"
                    min="0"
                    max="100"
                    step="1"
                    value={positionAllocation}
                    onChange={(e) => {
                      setPositionAllocation(e.target.value);
                      markSettingsChanged();
                    }}
                  />
                  <small>
                    Percentage of available capital allocated per position.
                  </small>
                </div>

              </div>

              <div className="backtest-section-divider" />

              <div className="backtest-panel-heading">
                <div>
                  <h3>Trade assumptions</h3>
                  <p>These values are inherited from your global settings.</p>
                </div>
                <span className="sf-pill sf-pill--step sf-step--backtest backtest-source-tag">Global settings</span>
              </div>

              <div className="backtest-information-grid">

                <div className="backtest-information-item">
                  <span>Maker fee <InfoTip label="About the maker fee" text={STRATEGY_TIPS.makerFee} /></span>
                  <strong>{settings.makerFee ?? DEFAULT_MAKER_FEE}%</strong>
                </div>

                <div className="backtest-information-item">
                  <span>Taker fee <InfoTip label="About the taker fee" text={STRATEGY_TIPS.takerFee} /></span>
                  <strong>{settings.takerFee ?? DEFAULT_TAKER_FEE}%</strong>
                </div>

                <div className="backtest-information-item">
                  <span>Slippage <InfoTip label="About slippage" text={STRATEGY_TIPS.slippage} /></span>
                  <strong>{settings.slippage ?? 0}%</strong>
                </div>

                <div className="backtest-information-item">
                  <span>Starting capital <InfoTip label="About starting capital" text={STRATEGY_TIPS.capital} /></span>
                  <strong>
                    {formatCurrency(settings.initialCapital ?? 10000)}
                  </strong>
                </div>

                <div className="backtest-information-item">
                  <span>Execution <InfoTip label="About execution" text={STRATEGY_TIPS.execution} /></span>
                  <strong>Current candle close</strong>
                </div>

                <div className="backtest-information-item">
                  <span>Direction <InfoTip label="About direction" text={STRATEGY_TIPS.direction} /></span>
                  <strong>
                    {isPairsTrading
                      ? "Hedged pairs"
                      : DIRECTION_PRINCIPLES.includes(principle)
                        ? DIRECTION_LABELS[parameterValues.trade_direction || "both"]
                        : "Long only"}
                  </strong>
                </div>

              </div>

              <div className="backtest-settings-note">
                <span>To change fees, slippage or starting capital, visit global settings.</span>
                <button className="sf-link"
                  type="button"
                  onClick={() => navigate("/settings")}
                >
                  Edit settings
                </button>
              </div>

              <div className="backtest-section-divider" />

              <div className="backtest-panel-heading">
                <div>
                  <h3>Strategy and data overview</h3>
                  <p>Configuration inherited from the previous steps.</p>
                </div>
                <span className="sf-pill sf-pill--step sf-step--backtest backtest-source-tag">From configuration</span>
              </div>

              <div className="backtest-overview-grid">

                <div className="backtest-overview-item">
                  <span>Strategy principle</span>
                  <strong>
                    {selectedPrinciple?.name ||
                      ({
                        mean_reversion: "Mean Reversion",
                        trend_following: "Trend Following",
                        pairs_trading: "Pairs Trading",
                        rule_based: "Rule Based"
                      }[principle] || "Not selected")}
                  </strong>
                </div>

                <div className="backtest-overview-item">
                  <span>Market</span>
                  <strong>
                    {selectedCrypto?.symbol || "-"}
                    {isPairsTrading
                      ? ` / ${selectedCrypto2?.symbol || "-"}`
                      : ""}
                  </strong>
                </div>

                <div className="backtest-overview-item">
                  <span>Timeframe</span>
                  <strong>{timeframe || "-"}</strong>
                </div>

                <div className="backtest-overview-item">
                  <span>{principle === "rule_based" ? "Rule blocks" : "Selected features"}</span>
                  <strong>
                    {principle === "rule_based"
                      ? (parameterValues.tokens || []).length
                      : Object.keys(FEATURES).filter(
                          key => parameterValues[key] === true
                        ).length}
                  </strong>
                </div>

              </div>

              <div className="backtest-data-split">

                <div className="backtest-data-split-heading">
                  <div>
                    <h4>Data split <InfoTip label="About the data split" text={STRATEGY_TIPS.inSample} /></h4>
                    <p>Historical data is divided into development and validation periods.</p>
                  </div>

                  <span className="backtest-data-range">
                    {computedDates
                      ? `${computedDates.trainStart} – ${computedDates.testEnd}`
                      : "Dataset unavailable"}
                  </span>
                </div>

                <div className="backtest-split-bar">
                  <div
                    className="backtest-split-in-sample"
                    style={{ width: `${trainSplit}%` }}
                  />
                  <div
                    className="backtest-split-out-sample"
                    style={{ width: `${100 - trainSplit}%` }}
                  />
                </div>

                <div className="backtest-split-legend">
                  <div>
                    <span className="backtest-split-dot in-sample" />
                    <span>In-Sample</span>
                    <strong>{trainSplit}%</strong>
                  </div>

                  <div>
                    <span className="backtest-split-dot out-sample" />
                    <span>Out-of-Sample</span>
                    <strong>{100 - trainSplit}%</strong>
                  </div>
                </div>
              </div>

              {error && errorContext === "backtest" && (
                <div className="sf-alert sf-alert--error" role="alert">{error}</div>
              )}

              <div className="workspace-card-footer">
                <span>
                  {hasUnsavedChanges
                    ? "Save your strategy changes before running the backtest."
                    : !selectedStrategyId
                      ? "Save your strategy before running the backtest."
                      : "Your saved strategy is ready for evaluation."}
                </span>

                <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
                  {saveSuccess && (
                    <span className="sf-pill sf-pill--saved">Strategy saved
                    </span>
                  )}

                  {/* Save here too, so a change to sizing or allocation does
                      not need a scroll back to step 01. */}
                  {(hasUnsavedChanges || !selectedStrategyId) && (
                    <button
                      className="sf-button sf-button--secondary"
                      onClick={() => handleSaveStrategy("backtest")}
                      disabled={loading || isSaving}
                    >
                      {isSaving ? "Saving..." : "Save Strategy"}
                    </button>
                  )}

                  <button
                    className="sf-button sf-button--primary"
                    onClick={handleRunBacktest}
                    disabled={loading || isSaving || !canPreview}
                  >
                    {isBacktesting
                      ? "Running backtest..."
                      : isSaving
                        ? "Saving strategy..."
                        : loading
                          ? "Updating preview..."
                          : hasUnsavedChanges
                          ? "Save strategy first"
                          : !selectedStrategyId
                            ? "Save strategy first"
                            : "Run Backtest"}
                  </button>
                </div>
              </div>

            </div>
          </section>

          <section
            id="step-review"
            className="workspace-section review-section sf-step--review"
          >
            <div className="workspace-section-heading">
              <div className="sf-step-number sf-step--review">04</div>
              <div>
                <h2>Review & refine</h2>
                <p>
                  Compare returns and risk, inspect individual trades,
                  then refine your parameters and rerun.
                </p>
              </div>

              {isBacktesting ? (
                <span className="sf-pill sf-pill--step sf-step--review section-status">
                  Backtest running...
                </span>
              ) : combinedResult ? (
                <span className="sf-pill sf-pill--step sf-step--review section-status">
                  Results ready
                </span>
              ) : null}
            </div>

            {/* With saved strategies the review tabs are always available, so
                earlier runs can be opened before a strategy is selected. */}
            {selectedStrategyId || savedStrategies.length > 0 ? (
              <div className="sf-card workspace-card review-card" id="backtest-results-anchor">
                <ErrorBoundary resetKey={combinedResult} title="The results could not be shown">

                {skippedOrders > 0 && dismissedOrderWarning !== combinedResult && (
                  <MinimumOrderWarning
                    title={skippedAfterDepletion
                      ? "Account almost empty: later orders were too small"
                      : "Some orders were too small"}
                    onDismiss={() => setDismissedOrderWarning(combinedResult)}
                  >
                    {skippedOrders} {skippedOrders === 1 ? "signal was" : "signals were"} not traded in this backtest
                    because the order was below the exchange minimum
                    {firstSkippedOrder ? ` (${formatCurrency(firstSkippedOrder.minimum_value)})` : ""} for the pair.{" "}
                    {skippedAfterDepletion ? (
                      <>
                        This started on {new Date(firstSkippedOrder.timestamp).toLocaleDateString()}, when losses and
                        trading costs had brought the account from {formatCurrency(backtestStartCapital)} down
                        to {formatCurrency(firstSkippedOrder.equity)}. A higher initial capital or allocation would
                        only postpone this; look at the number of trades and the costs per trade instead.
                      </>
                    ) : (
                      "Increase the initial capital or the position allocation to trade these signals."
                    )}
                  </MinimumOrderWarning>
                )}

                <div className="sf-tabs">
                  <button
                    className={activeView === "overview" ? "active" : ""}
                    onClick={() => setActiveView("overview")}
                  >
                    Overview
                  </button>

                  <button
                    className={activeView === "metrics" ? "active" : ""}
                    onClick={() => setActiveView("metrics")}
                  >
                    Metrics
                  </button>

                  <button
                    className={activeView === "history" ? "active" : ""}
                    onClick={() => setActiveView("history")}
                  >
                    Backtest run history
                  </button>
                </div>

                {activeView === "overview" && (
                  combinedResult ? (
                    <>
                      {/* PERFORMANCE SUMMARY */}

                      <div className="sf-metric-grid sf-metric-grid--four">

                        <div className="sf-metric-card">
                          <span>Total net profit <InfoTip label="About total net profit" text={STRATEGY_TIPS.netProfit} /></span>
                          <strong
                            className={
                              Number(combinedResult.metrics?.total_return || 0) >= 0
                                ? "sf-value--positive"
                                : "sf-value--negative"
                            }
                          >
                            {Number(combinedResult.metrics?.total_return || 0) >= 0
                              ? "+"
                              : ""}
                            {formatCurrency(combinedResult.metrics?.total_return)}
                          </strong>
                          <small>
                            {combinedResult.metrics?.account_depleted_at
                              ? `Account depleted on ${new Date(combinedResult.metrics.account_depleted_at).toLocaleString()}; trading stopped`
                              : "Strategy return"}
                          </small>
                        </div>

                        <div className="sf-metric-card">
                          <span>Win rate <InfoTip label="About win rate" text={STRATEGY_TIPS.winRate} /></span>
                          <strong>
                            {combinedResult.metrics?.win_rate != null
                              ? `${Number(combinedResult.metrics.win_rate).toFixed(1)}%`
                              : "N/A"}
                          </strong>
                          <small>Profitable closed trades</small>
                        </div>

                        <div className="sf-metric-card">
                          <span>Profit factor <InfoTip label="About profit factor" text={STRATEGY_TIPS.profitFactor} /></span>
                          <strong>
                            {combinedResult.metrics?.profit_factor != null
                              ? Number(combinedResult.metrics.profit_factor).toFixed(2)
                              : "N/A"}
                          </strong>
                          <small>Gross profit / gross loss</small>
                        </div>

                        <div className="sf-metric-card">
                          <span>Sharpe ratio <InfoTip label="About the Sharpe ratio" text={STRATEGY_TIPS.sharpe} /></span>
                          <strong>
                            {Number(
                              combinedResult.metrics?.sharpe_ratio || 0
                            ).toFixed(2)}
                          </strong>
                          <small>Risk-adjusted return</small>
                        </div>

                      </div>

                      {/* EQUITY CURVE */}

                      <div
                        id="equity-curve-section"
                        className="review-chart-container"
                      >
                        <div className="workspace-card-heading">
                          <div>
                            <h3>Equity curve comparison <InfoTip label="About the equity curve" text={STRATEGY_TIPS.equityCurve} /></h3>
                            <p>
                              Strategy performance compared with buy and hold
                              over the same historical period.
                            </p>
                          </div>
                        </div>

                        <EquityCurve
                          data={combinedResult?.equity_curve}
                          splitDate={computedDates?.trainEnd}
                          symA={selectedCrypto?.symbol}
                          symB={selectedCrypto2?.symbol}
                          focusedTradeCycle={focusedTradeCycle}
                        />
                      </div>

                      {/* TRADE LOG */}

                      <div className="review-trade-log">
                        <TradeLogTable
                          trades={combinedResult?.trades}
                          title="Trade Log"
                          isPairs={isPairsTrading}
                          symA={selectedCrypto?.symbol || "Asset A"}
                          symB={selectedCrypto2?.symbol || "Asset B"}
                          onTradeClick={setFocusedTrade}
                          selectedTrade={focusedTrade}
                          hint="Click a trade to show its signal in the price chart (step 02) ↑"
                          hintTone="pink"
                          currency={quote}
                        />

                        {renderTradeDetails()}
                      </div>
                    </>
                  ) : (
                    <div className="workspace-empty">
                      <h3>No backtest results to display</h3>
                      <p>
                        {selectedStrategyId
                          ? "Run a backtest or restore a previous run from the history tab."
                          : "Select a strategy and run a backtest, or open one of your earlier runs."}
                      </p>
                      {selectedStrategyId ? (
                        <button
                          type="button"
                          className="sf-button sf-button--secondary"
                          onClick={() => navigateToStep("step-backtest")}
                        >
                          Go to backtest
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="sf-button sf-button--secondary"
                          onClick={() => setActiveView("history")}
                        >
                          Open backtest run history
                        </button>
                      )}
                    </div>
                  )
                )}

                {activeView === "metrics" && combinedResult && (
                  <div className="review-metrics-detail">

                    <div className="sf-tabs">
                      <button
                        className={dataTab === "combined" ? "active" : ""}
                        onClick={() => setDataTab("combined")}
                      >
                        Combined 100%
                      </button>

                      <button
                        className={dataTab === "training" ? "active" : ""}
                        onClick={() => setDataTab("training")}
                      >
                        In-sample {trainSplit}%
                      </button>

                      <button
                        className={dataTab === "testing" ? "active" : ""}
                        onClick={() => setDataTab("testing")}
                      >
                        Out-of-sample {100 - trainSplit}%
                      </button>
                    </div>

                    <BacktestMetrics
                      metrics={
                        dataTab === "training"
                          ? trainResult?.metrics
                          : dataTab === "testing"
                            ? testResult?.metrics
                            : combinedResult?.metrics
                      }
                      trades={
                        dataTab === "training"
                          ? trainResult?.trades
                          : dataTab === "testing"
                            ? testResult?.trades
                            : combinedResult?.trades
                      }
                      bnhReturnPct={bnhReturnPct}
                      bnhReturnAbs={bnhReturnAbs}
                    />

                    <SlippageSensitivity
                      BASE_URL={BASE_URL}
                      currency={quote}
                      strategyId={selectedStrategyId}
                      startDate={computedDates?.trainStart}
                      endDate={computedDates?.testEnd}
                      positionSizing={positionSizing}
                      positionAllocation={Number(positionAllocation) / 100}
                      initialCapital={Number(settings.initialCapital ?? 10000)}
                    />
                  </div>
                )}
                {activeView === "metrics" && !combinedResult && (
                  <div className="workspace-empty">
                    <h3>No metrics available</h3>
                    <p>Run a backtest or restore a previous run to view its metrics.</p>
                  </div>
                )}
                {activeView === "history" && (
                  <BacktestHistory
                    BASE_URL={BASE_URL}
                    strategies={savedStrategies}
                    currentStrategyId={selectedStrategyId}
                    onOpenStrategy={(strategyId) => {
                      navigate(`/workspace/edit?strategy_id=${strategyId}`);
                    }}
                    onRunBacktest={(strategyId) => {
                      navigate(`/workspace/edit?strategy_id=${strategyId}&run_backtest=true`);
                    }}
                    onViewResults={(backtestId, strategyId) => {
                      navigate(
                        `/workspace/edit?strategy_id=${strategyId}&backtest_id=${backtestId}`
                      );
                    }}
                  />
                )}

                </ErrorBoundary>
              </div>
            ) : (
              <div className="sf-card workspace-card review-empty">
                <div>
                  <h3>Your results will appear here.</h3>
                  <p>
                    Save your strategy, configure the backtest and run it
                    to see performance metrics, equity curves and individual
                    trades.
                  </p>
                </div>

                <button
                  className="sf-button sf-button--secondary"
                  onClick={() => navigateToStep("step-backtest")}
                >
                  Go to backtest ↑
                </button>
              </div>
            )}
          </section>

          {/* ITERATION FOOTER */}

          <div className="review-iteration-footer">
            <div>
              <h3>Your next iteration starts here.</h3>
              <p>
                Review the results, adjust your parameters above,
                preview the signals and rerun the backtest.
              </p>
              {error && errorContext === "review" && (
                <div className="sf-alert sf-alert--error" role="alert">{error}</div>
              )}
            </div>

            <div className="review-iteration-actions">
              <button
                className="sf-button sf-button--secondary"
                onClick={() => navigateToStep("step-configure")}
              >
                Refine parameters
              </button>

              <button
                className="sf-button sf-button--primary"
                onClick={() => handleSaveStrategy("review")}
                disabled={isSaving || loading || !canPreview}
              >
                {isSaving ? "Saving..." : "Save Strategy"}
              </button>
            </div>
          </div>
          <div className="workspace-disclaimer">
            Historical research only. No live trading or execution.
            <span>Results do not guarantee future performance.</span>
          </div>

        </div>
      )}
    </>
  );
}