import { useEffect, useMemo, useState } from "react";

import InfoTip from "../InfoTip";

import {
  fmtMoney,
  fmtPercent,
  formatPrinciple,
  getId,
  getStrategyName,
  marketName,
  quoteCurrency,
} from "../sessions/sessionUtils";

const STEPS = [
  { n: "01", label: "Strategy & amount", tone: "build" },
  { n: "02", label: "Costs & limits", tone: "preview" },
  { n: "03", label: "Checklist & confirm", tone: "backtest" },
];

// Editable limits (6.5.2). There is no upper limit: only Kraken's minimum
// order size applies. Percentages are of the session amount.
const LIMIT_FIELDS = [
  {
    key: "maxOrderAmount",
    label: "Maximum order amount",
    unit: "quote",
    step: "0.01",
    tip: "The largest single order this session may send. A larger order is not sent to Kraken and the session pauses, because it points to a calculation error. The default is the session amount times your position allocation.",
  },
  {
    key: "ordersPerHour",
    label: "Orders per hour",
    unit: "orders",
    step: "1",
    tip: "When the session has sent this many orders in the last hour, the next order is not sent and the session pauses. This stops a strategy that trades far more often than expected. The default is three times the busiest hour in Paper Trading.",
  },
  {
    key: "ordersPerDay",
    label: "Orders per 24 hours",
    unit: "orders",
    step: "1",
    tip: "The same check over the last 24 hours. The default is three times the busiest day in Paper Trading.",
  },
  {
    key: "dailyLossPct",
    label: "Loss limit per day",
    unit: "%",
    step: "0.1",
    money: true,
    tip: "Percentage of the session amount. When the session has lost this much since the start of the day (UTC), it pauses. The position is kept, not sold.",
  },
  {
    key: "sessionLossPct",
    label: "Loss limit for the session",
    unit: "%",
    step: "0.1",
    money: true,
    tip: "Percentage of the session amount. When the session has lost this much since it started, it pauses. The position is kept, not sold.",
  },
  {
    key: "maxPriceDeviationPct",
    label: "Price check",
    unit: "%",
    step: "0.1",
    tip: "Before each order, the current Kraken price is compared with the price the strategy decided on. If they differ by more than this percentage, the order is not sent: the data may be outdated or the price is moving too fast.",
  },
  {
    key: "maxSpreadPct",
    label: "Spread check",
    unit: "%",
    step: "0.01",
    tip: "The spread is the gap between the best buy and sell price on Kraken. A market order pays part of it. If the spread is wider than this percentage, the order is not sent, because the market is too thin at that moment.",
  },
];

const COST_TIPS = {
  taker:
    "What Kraken charges for each market order, as a percentage of the order value. It is read from your own Kraken account and drops as your 30-day trading volume grows.",
  slippage:
    "The expected difference between the price when the signal comes and the price the order actually fills at. It comes from your strategy settings, and backtests and Paper Trading use the same assumption.",
  roundTrip:
    "A complete trade buys and later sells, so it pays the taker fee and slippage twice. A trade only makes money when the price moves more than this.",
  warning:
    "Twice the round-trip costs. If a strategy earns less than this per trade before costs, the costs take most of the profit.",
  margin:
    "The opening fee is charged once when the short opens. The rollover fee is charged every 4 hours while the short stays open. Both are on the value of the short.",
};

const CHECKLIST_TIPS = {
  paper_trades:
    "Enough completed trades show that orders, fills and costs work end to end. Too few trades say little about how the strategy behaves.",
  paper_days:
    "A longer run covers more market conditions, such as quiet and volatile periods, and more of the worker's day-to-day behaviour.",
  paper_net_result:
    "The total profit or loss in Paper Trading after fees and slippage. A negative result means the strategy lost money on the same market data, before any real money was involved.",
  paper_drawdown:
    "Drawdown is the largest drop from a peak in value. If Paper Trading drops much further than the backtest did, the strategy behaves differently on live data than in the test.",
  kraken_funds:
    "The session buys with the money in the pair's currency (USD for BTC/USD, EUR for BTC/EUR) that is free on your Kraken account (not held by open orders). StratForge cannot deposit money: deposit on Kraken itself. Without enough funds, orders are refused and the session pauses.",
};

const PAPER_TRADES = "paper_trades";

function Stepper({ step }) {
  return (
    <ol className="ts-stepper">
      {STEPS.map((item, index) => {
        const number = index + 1;
        const state = number === step ? "current" : number < step ? "done" : "todo";

        return (
          <li key={item.n} className={`ts-stepper__item is-${state} sf-step--${item.tone}`}>
            <span className="sf-step-number">{item.n}</span>
            {item.label}
          </li>
        );
      })}
    </ol>
  );
}

const fmtValue = (item, currency) => {
  if (item.value == null) return "not available";
  if (item.key === "paper_days") return `${item.value} days`;
  if (item.key === "paper_net_result") return fmtMoney(item.value, currency);
  if (item.key === "paper_drawdown") {
    if (item.backtest == null) return fmtPercent(item.value);
    return `${fmtPercent(item.value)} (backtest ${fmtPercent(item.backtest)}, limit ${fmtPercent(item.limit)})`;
  }
  if (item.key === "kraken_funds") return `${fmtMoney(item.value, currency)} free, ${fmtMoney(item.amount, currency)} needed`;
  return String(item.value);
};

// Starting a live session (8.7, step 4): strategy and amount, then the costs at
// the user's actual fee tier and the limits, then the checklist and an
// explicit confirmation with a 2FA code (RISK-14, RISK-15, RISK-16).
export default function LiveSessionWizard({
  api,
  withStepUp,
  strategies = [],
  strategiesLoading,
  currencies = [],
  paperSession,
  onStarted,
  onClose,
}) {
  const [step, setStep] = useState(1);
  const [strategyId, setStrategyId] = useState(paperSession ? String(paperSession.strategy_id) : "");
  const [amount, setAmount] = useState("");
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [limits, setLimits] = useState({});
  const [confirmed, setConfirmed] = useState({});
  const [realMoney, setRealMoney] = useState(false);
  const [marginConfirmed, setMarginConfirmed] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  const strategy = useMemo(
    () => strategies.find((s) => String(getId(s)) === String(strategyId)) ?? null,
    [strategies, strategyId]
  );

  // Every principle except rule-based may go short; a short goes through
  // Kraken spot margin (6.2.2, AT-12). A long-only strategy stays on spot.
  const goesShort = Boolean(strategy)
    && strategy.principle !== "rule_based"
    && strategy.parameters?.trade_direction !== "long";
  const amountNumber = Number(amount);
  // The session trades in the quote currency of the pair (USD or EUR).
  const currency = quoteCurrency(strategy?.crypto1, currencies);
  const money = (value) => fmtMoney(value, currency);

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape" && !starting) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [starting, onClose]);

  const loadPreview = async () => {
    setPreviewLoading(true);
    setError("");

    try {
      const query = new URLSearchParams({ strategy_id: strategyId, amount: String(amountNumber) });
      if (paperSession) query.set("paper_session_id", paperSession.id);
      // The worker fetches the actual fee tier from Kraken; this can take a few seconds.
      const result = await api(`/live-trading/start-preview?${query}`);
      setPreview(result);
      setLimits(result.limits ?? {});
      setConfirmed({});
      setMarginConfirmed(false);
      setStep(2);
    } catch (e) {
      setError(e.message || "Could not prepare the session.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const failed = (preview?.checklist ?? []).filter((item) => !item.passed);
  const allConfirmed = failed.every((item) => confirmed[item.key]);
  const lossMoney = (pct) =>
    pct !== "" && pct != null && Number.isFinite(Number(pct)) ? money((amountNumber * Number(pct)) / 100) : "—";
  // An empty field falls back to the default limit, as the backend does.
  const effectiveLimit = (key) => (limits[key] === "" || limits[key] == null ? preview?.limits?.[key] : limits[key]);

  const start = async () => {
    setStarting(true);
    setError("");

    const body = {
      strategy_id: Number(strategyId),
      amount: amountNumber,
      confirm_real_money: realMoney,
      confirm_margin: goesShort && marginConfirmed,
      acknowledge_few_paper_trades: Boolean(confirmed[PAPER_TRADES]),
      acknowledged_checklist: failed.map((item) => item.key).filter((key) => key !== PAPER_TRADES && confirmed[key]),
      risk_limits: Object.fromEntries(
        Object.entries(limits)
          .filter(([, value]) => value !== "" && value != null)
          .map(([key, value]) => [key, Number(value)])
      ),
      paper_session_id: paperSession ? Number(paperSession.id) : null,
    };

    try {
      const created = await withStepUp(() =>
        api("/live-trading/sessions", { method: "POST", body: JSON.stringify(body) })
      );
      onStarted(created);
    } catch (e) {
      if (!e?.cancelled) setError(e.message || "The live session could not be started.");
    } finally {
      setStarting(false);
    }
  };

  const costs = preview?.costs;
  const paper = preview?.paper;
  const margin = preview?.margin;

  return (
    <div
      className="sf-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !starting) onClose();
      }}
    >
      <div className="sf-modal ts-wizard lt-wizard" role="dialog" aria-modal="true" aria-labelledby="lt-wizard-title">
        <div className="ts-wizard__head">
          <h2 id="lt-wizard-title">
            New live session <span className="sf-pill sf-pill--warning">Real money</span>
          </h2>
          <button type="button" className="ts-wizard__close" aria-label="Close" onClick={onClose} disabled={starting}>
            ×
          </button>
        </div>

        <Stepper step={step} />

        <div className="ts-wizard__body">
          {step === 1 && (
            <>
              {paperSession && (
                <div className="sf-note">
                  Going live from paper session #{paperSession.id}: same strategy, compared with its results.
                </div>
              )}

              <label className="sf-field">
                <span>Strategy</span>
                <select
                  value={strategyId}
                  onChange={(e) => setStrategyId(e.target.value)}
                  disabled={strategiesLoading || Boolean(paperSession)}
                >
                  <option value="">{strategiesLoading ? "Loading strategies…" : "Choose a strategy"}</option>
                  {strategies.map((item) => (
                    <option key={getId(item)} value={getId(item)}>
                      {getStrategyName(item)}
                    </option>
                  ))}
                </select>
              </label>

              {strategy && (
                <p className="sf-note">
                  {formatPrinciple(strategy.principle)} · {marketName(strategy, currencies)} · {strategy.timeframe}
                </p>
              )}
              {goesShort && (
                <div className="sf-alert sf-alert--warning">
                  This strategy can go short. Longs are bought on the spot market; a short is opened with Kraken spot
                  margin (leverage 2, never larger than the session amount)
                  {strategy.crypto2 != null ? ", so in pairs trading the short leg uses margin" : ""}. Margin
                  must be enabled on your Kraken account.
                </div>
              )}

              <label className="sf-field">
                <span>Amount for this session ({currency})</span>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  placeholder="for example 100"
                />
                <small>
                  The most this session may invest. Other sessions share the same balance on Kraken; there is no
                  maximum, only Kraken's minimum order size.
                </small>
              </label>
            </>
          )}

          {step === 2 && preview && (
            <>
              <span className="sf-label">Costs at your fee tier</span>
              <dl className="lt-facts">
                <div>
                  <dt>
                    Your taker fee on Kraken <InfoTip floating label="About the taker fee" text={COST_TIPS.taker} />
                  </dt>
                  <dd>{fmtPercent(costs.taker_fee_pct, 3)}</dd>
                </div>
                <div>
                  <dt>
                    Slippage assumption <InfoTip floating label="About slippage" text={COST_TIPS.slippage} />
                  </dt>
                  <dd>{fmtPercent(costs.slippage_pct, 3)}</dd>
                </div>
                <div>
                  <dt>
                    Round trip (buy and sell){" "}
                    <InfoTip floating label="About the round-trip costs" text={COST_TIPS.roundTrip} />
                  </dt>
                  <dd>{fmtPercent(costs.round_trip_cost_pct, 3)}</dd>
                </div>
                <div>
                  <dt>
                    Warning below a gross return per trade of{" "}
                    <InfoTip floating label="About the warning threshold" text={COST_TIPS.warning} />
                  </dt>
                  <dd>{fmtPercent(costs.warning_threshold_pct, 3)}</dd>
                </div>
              </dl>
              <p className="sf-note">
                A trade only makes money when it earns more than the round-trip costs. The fee falls as your 30-day
                volume on Kraken grows.
              </p>

              {margin?.used && (
                <>
                  <span className="sf-label">
                    Extra costs of a short · spot margin{" "}
                    <InfoTip floating label="About the margin fees" text={COST_TIPS.margin} />
                  </span>
                  <dl className="lt-facts">
                    {margin.fees.map((fee) => (
                      <div key={fee.instrument_id}>
                        <dt>{fee.symbol ?? `Pair ${fee.instrument_id}`}</dt>
                        <dd>
                          {fmtPercent(fee.opening_fee_pct, 3)} to open, {fmtPercent(fee.rollover_fee_pct_per_4h, 3)}{" "}
                          per 4 hours
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="sf-note">
                    Kraken charges these on top of the taker fee, on the value of the short. They are paid while the
                    short is open, so they grow with time. Backtests and Paper Trading count them too.
                  </p>
                </>
              )}

              <span className="sf-label">Limits · checked before every order</span>
              <div className="lt-limits">
                {LIMIT_FIELDS.map((field) => (
                  <label key={field.key} className="sf-field">
                    <span>
                      {field.label} ({field.unit === "quote" ? currency : field.unit}){" "}
                      <InfoTip floating label={`About ${field.label.toLowerCase()}`} text={field.tip} />
                    </span>
                    <input
                      type="number"
                      min="0"
                      step={field.step}
                      value={limits[field.key] ?? ""}
                      onChange={(e) => setLimits({ ...limits, [field.key]: e.target.value })}
                    />
                    {field.money && <small>= {lossMoney(limits[field.key])}</small>}
                  </label>
                ))}
              </div>
              <p className="sf-note">
                At a loss limit or unusual behaviour the session pauses; a pause never sells the position.
              </p>
            </>
          )}

          {step === 3 && preview && (
            <>
              <span className="sf-label">Paper Trading results</span>
              {paper ? (
                <dl className="lt-facts">
                  <div>
                    <dt>Paper session</dt>
                    <dd>#{paper.session_id}</dd>
                  </div>
                  <div>
                    <dt>Net result</dt>
                    <dd>{money(paper.net_result)}</dd>
                  </div>
                  <div>
                    <dt>Trades</dt>
                    <dd>{paper.trades ?? "—"}</dd>
                  </div>
                  <div>
                    <dt>Max. drawdown</dt>
                    <dd>{fmtPercent(paper.max_drawdown_pct)}</dd>
                  </div>
                </dl>
              ) : (
                <p className="sf-note">This strategy has no Paper Trading session yet.</p>
              )}
              <p className="sf-note">
                Paper Trading mainly tests that the system works. The number of trades is usually too small to prove a
                strategy is profitable, and live results will differ. Past results are no forecast.
              </p>

              <span className="sf-label">Checklist</span>
              <ul className="lt-checklist">
                {preview.checklist.map((item) => (
                  <li key={item.key} className={item.passed ? "is-passed" : "is-failed"}>
                    <span>
                      {item.passed ? "✓" : "!"} {item.label}: <b>{fmtValue(item, currency)}</b>
                      {CHECKLIST_TIPS[item.key] && (
                        <InfoTip floating label="About this check" text={CHECKLIST_TIPS[item.key]} />
                      )}
                    </span>
                    {item.key === "kraken_funds" && !item.passed && (
                      <small>Deposit funds on Kraken itself; StratForge can not deposit or move money.</small>
                    )}
                    {!item.passed && (
                      <label>
                        <input
                          type="checkbox"
                          checked={Boolean(confirmed[item.key])}
                          onChange={(e) => setConfirmed({ ...confirmed, [item.key]: e.target.checked })}
                        />
                        I understand and want to go live anyway
                      </label>
                    )}
                  </li>
                ))}
              </ul>

              <div className="ts-review">
                <p>
                  This session may invest up to <b>{money(amountNumber)}</b> of real money from your Kraken
                  account. Maximum loss before the session pauses: {lossMoney(effectiveLimit("dailyLossPct"))} per
                  day, {lossMoney(effectiveLimit("sessionLossPct"))} in total.
                </p>
                <p>
                  When something goes wrong (outdated data, refused orders, a difference with Kraken) the session
                  pauses without selling, and you get a notification. Only you can resume it.
                </p>
              </div>

              {margin?.used && (
                <div className="ts-review">
                  <p>
                    <b>Shorts use Kraken spot margin.</b> In the EEA this service is offered by Payward Trading Ltd and
                    is not regulated, so you don't get the protection of a regulated service. Your whole Kraken
                    balance is collateral. With leverage {margin.leverage} and a short no larger than the session
                    amount, Kraken sends a margin call after a price rise of about {margin.margin_call_price_rise_pct}%
                    and closes the short at about {margin.liquidation_price_rise_pct}%. The loss limits pause the
                    session long before that, but only while the worker runs.
                  </p>
                </div>
              )}

              <label className="lt-confirm">
                <input type="checkbox" checked={realMoney} onChange={(e) => setRealMoney(e.target.checked)} />
                I understand this session trades with real money and can lose it.
              </label>
              {margin?.used && (
                <label className="lt-confirm">
                  <input
                    type="checkbox"
                    checked={marginConfirmed}
                    onChange={(e) => setMarginConfirmed(e.target.checked)}
                  />
                  I understand shorts use unregulated spot margin and that my whole Kraken balance is collateral.
                </label>
              )}
            </>
          )}

          {error && (
            <div className="sf-alert sf-alert--error" role="alert">
              {error}
            </div>
          )}
        </div>

        <div className="ts-wizard__foot">
          <span>{step === 3 ? "Starting asks for a 2FA code." : "The session does not start until you confirm."}</span>
          <div>
            {step === 1 ? (
              <button type="button" className="sf-button sf-button--secondary" onClick={onClose}>
                Cancel
              </button>
            ) : (
              <button
                type="button"
                className="sf-button sf-button--secondary"
                onClick={() => setStep(step - 1)}
                disabled={starting}
              >
                ← Back
              </button>
            )}

            {step === 1 && (
              <button
                type="button"
                className="sf-button sf-button--primary"
                onClick={loadPreview}
                disabled={!strategy || !(amountNumber > 0) || previewLoading}
              >
                {previewLoading ? "Fetching your fee tier…" : "Next →"}
              </button>
            )}
            {step === 2 && (
              <button type="button" className="sf-button sf-button--primary" onClick={() => setStep(3)}>
                Next →
              </button>
            )}
            {step === 3 && (
              <button
                type="button"
                className="sf-button sf-button--primary"
                onClick={start}
                disabled={
                  starting ||
                  !realMoney ||
                  (margin?.used && !marginConfirmed) ||
                  !allConfirmed ||
                  preview.emergency_stop_active
                }
              >
                {starting ? "Starting…" : "Start live session"}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
