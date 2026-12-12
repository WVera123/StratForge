// Shared helpers for the trading session pages and their components.

export const ACTIVE_STATUSES = ["running", "paused"];
// A live session is also active while it sells its position or is held by
// the emergency stop (research document 6.5.4).
export const LIVE_ACTIVE_STATUSES = ["running", "paused", "stopping", "emergency_stopped"];

export const STATUS_LABELS = {
  stopping: "Stopping",
  emergency_stopped: "Emergency stop",
};

export const TIMEFRAME_SECONDS = {
  "1m": 60,
  "5m": 300,
  "15m": 900,
  "1h": 3600,
  "4h": 14400,
  "1d": 86400,
};

export const TIMEFRAME_WORDS = {
  "1m": "1-minute",
  "5m": "5-minute",
  "15m": "15-minute",
  "1h": "1-hour",
  "4h": "4-hour",
  "1d": "daily",
};

export const asArray = (value) =>
  Array.isArray(value)
    ? value
    : value?.items ?? value?.strategies ?? value?.sessions ?? [];

export const getId = (item) =>
  item?.id ?? item?.strategy_id ?? item?.strategyId;

export const getStrategyName = (item) =>
  item?.title ?? item?.name ?? item?.strategy_name ?? `Strategy ${getId(item) ?? ""}`;

export const getConfig = (strategy) =>
  strategy?.parameters ?? strategy?.configuration ?? strategy?.config ?? {};

export const formatPrinciple = (value) =>
  String(value ?? "")
    .replaceAll("_", " ")
    .replace(/^\w/, (c) => c.toUpperCase());

// Symbol of an instrument id, e.g. "BTCUSD".
export const instrumentName = (instrumentId, currencies = []) => {
  if (instrumentId == null) return "—";

  const currency = currencies.find((c) => String(c.id) === String(instrumentId));

  if (currency?.base_asset && currency?.quote_asset) {
    return `${currency.base_asset}${currency.quote_asset}`;
  }

  return currency?.symbol ?? `Unknown (${instrumentId})`;
};

// Currency an instrument is priced and traded in: "USD" for BTC/USD, "EUR" for BTC/EUR.
export const quoteCurrency = (instrumentId, currencies = [], fallback = "USD") => {
  const currency = currencies.find((c) => String(c.id) === String(instrumentId));
  return String(currency?.quote_asset || fallback).toUpperCase();
};

// "$" for USD, "€" for EUR; the code itself for any other currency.
export const currencySign = (code = "USD") =>
  ({ USD: "$", EUR: "€" })[String(code).toUpperCase()] ?? `${String(code).toUpperCase()} `;

// "BTCUSD" or "BTCUSD / ETHUSD" for a session or a saved strategy.
export const marketName = (item, currencies = []) => {
  if (!item) return "—";

  const first = item.instrument_id ?? item.instrumentId ?? item.crypto1;
  const second = item.instrument2_id ?? item.crypto2;
  const name = instrumentName(first, currencies);

  return second != null ? `${name} / ${instrumentName(second, currencies)}` : name;
};

export const fmtMoney = (value, currency = "USD") => {
  const n = Number(value);

  return Number.isFinite(n)
    ? new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(n)
    : "—";
};

export const fmtSignedPct = (value) => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return `${n > 0 ? "+" : ""}${n.toFixed(2)}%`;
};

export const fmtPercent = (value, digits = 2) => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return `${Number(n.toFixed(digits))}%`;
};

export const fmtDateTime = (value) => {
  if (!value) return "—";
  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString(undefined, {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
};

export const sessionReturn = (session) => {
  const initial = Number(session?.initial_capital ?? 0);
  const equity = Number(session?.equity ?? session?.cash ?? 0);
  return initial > 0 ? ((equity - initial) / initial) * 100 : 0;
};

export const statusTone = (status) => {
  const normalized = String(status ?? "").toLowerCase();
  // Running is monitoring (step 03, amber); paused and stopped are step 04 (pink).
  if (normalized === "running") return "running";
  if (normalized === "paused") return "paused";
  if (normalized === "stopped") return "stopped";
  if (normalized === "stopping") return "paused";
  if (normalized === "emergency_stopped") return "emergency";
  return "neutral";
};

// Execution assumptions in one shape, whether they come from the global
// Settings (allocation stored as 0-100) or from a session snapshot (stored as 0-1).
export const normalizeAssumptions = (raw = {}, { allocationIsFraction = false } = {}) => {
  const pick = (...keys) => {
    for (const key of keys) {
      if (raw?.[key] !== undefined && raw?.[key] !== null && raw?.[key] !== "") {
        return raw[key];
      }
    }
    return undefined;
  };

  const allocation = Number(pick("positionAllocation", "position_allocation") ?? (allocationIsFraction ? 1 : 100));

  return {
    initialCapital: Number(pick("initialCapital", "initial_capital") ?? 10000),
    takerFee: Number(pick("takerFee", "taker_fee") ?? 0),
    makerFee: Number(pick("makerFee", "maker_fee") ?? 0),
    slippage: Number(pick("slippage") ?? 0),
    spreadMode: String(pick("spreadMode", "spread_mode") ?? "observed"),
    spread: Number(pick("spread") ?? 0),
    positionSizing: String(pick("positionSizing", "position_sizing") ?? "fixed"),
    allocationPct: allocationIsFraction ? allocation * 100 : allocation,
  };
};

export const describeSpread = (a) =>
  a.spreadMode === "fixed"
    ? `fixed ${fmtPercent(a.spread, 3)}`
    : `observed bid/ask${a.spread > 0 ? ` (fallback ${fmtPercent(a.spread, 3)})` : ""}`;

export const describeSizing = (a) =>
  `${a.positionSizing === "compounding" ? "Compounding" : "Fixed"} · ${fmtPercent(a.allocationPct, 0)}`;

// The strategy is evaluated when a candle closes. Candle boundaries are UTC
// (a daily candle closes at 00:00 UTC), so the next close is the next multiple
// of the timeframe length since the Unix epoch.
export const nextCandleClose = (timeframe, now = Date.now()) => {
  const seconds = TIMEFRAME_SECONDS[timeframe];
  if (!seconds) return null;

  const length = seconds * 1000;
  const close = Math.floor(now / length) * length + length;

  return {
    close: new Date(close),
    remainingMs: close - now,
    progress: 1 - (close - now) / length,
  };
};

export const formatCountdown = (ms) => {
  const total = Math.max(0, Math.floor(ms / 1000));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;

  if (hours > 0) return `${hours}h ${String(minutes).padStart(2, "0")}m`;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
};

export const formatUtcTime = (date, timeframe) => {
  const options = { hour: "2-digit", minute: "2-digit", timeZone: "UTC", hour12: false };

  if (timeframe === "1d") {
    return `${date.toLocaleDateString(undefined, { day: "2-digit", month: "short", timeZone: "UTC" })} 00:00 UTC`;
  }

  return `${date.toLocaleTimeString(undefined, options)} UTC`;
};

// One place for the explanations, so the same term reads the same everywhere.
export const TIPS = {
  equity: "Cash plus the current value of open positions.",
  availableCash: "Virtual cash that is not tied up in an open position.",
  realised: "Profit or loss of closed trades, after fees.",
  unrealised: "Profit or loss of positions that are still open, valued at the latest price.",
  netProfit: "Current equity minus the starting capital.",
  maxDrawdown: "Largest fall from a peak in equity, as a percentage of that peak.",
  profitFactor: "Gross profit divided by gross loss of closed trades. Above 1 means winners outweigh losers.",
  sharpe: "Return per unit of volatility. Higher is better; below 1 is usually considered weak.",
  capital: "Virtual money for this session only. Nothing is taken from a real account.",
  makerFee: "Exchange fee charged on every simulated limit order, as a percentage of the order value.",
  takerFee: "Exchange fee charged on every simulated market order, as a percentage of the order value.",
  slippage: "Extra price paid on top of the bid/ask, to account for the price moving while the order fills.",
  spread: "Difference between the best bid and ask. Observed uses Kraken's live quotes; fixed uses the percentage from Settings.",
  sizing: "Fixed uses the same amount per trade; compounding reinvests profits. Allocation is the share of capital per trade.",
};
