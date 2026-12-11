import { useEffect, useMemo, useState } from "react";

import {
  fmtMoney,
  fmtPercent,
  formatPrinciple,
  getId,
  getStrategyName,
  marketName,
} from "../sessions/sessionUtils";

const STEPS = [
  { n: "01", label: "Strategy & amount", tone: "indigo" },
  { n: "02", label: "Costs & limits", tone: "teal" },
  { n: "03", label: "Checklist & confirm", tone: "amber" },
];

// Editable limits (6.5.2). There is no upper limit: only Kraken's minimum
// order size applies. Percentages are of the session amount.
const LIMIT_FIELDS = [
  { key: "maxOrderAmount", label: "Maximum order amount", unit: "USD", step: "0.01" },
  { key: "ordersPerHour", label: "Orders per hour", unit: "orders", step: "1" },
  { key: "ordersPerDay", label: "Orders per 24 hours", unit: "orders", step: "1" },
  { key: "dailyLossPct", label: "Loss limit per day", unit: "%", step: "0.1", money: true },
  { key: "sessionLossPct", label: "Loss limit for the session", unit: "%", step: "0.1", money: true },
  { key: "maxPriceDeviationPct", label: "Price check", unit: "%", step: "0.1" },
  { key: "maxSpreadPct", label: "Spread check", unit: "%", step: "0.01" },
];

const PAPER_TRADES = "paper_trades";

function Stepper({ step }) {
  return (
    <ol className="ts-stepper">
      {STEPS.map((item, index) => {
        const number = index + 1;
        const state = number === step ? "current" : number < step ? "done" : "todo";

        return (
          <li key={item.n} className={`ts-stepper__item is-${state} ts-tone--${item.tone}`}>
            <span className="ts-badge">{item.n}</span>
            {item.label}
          </li>
        );
      })}
    </ol>
  );
}

const fmtValue = (item) => {
  if (item.value == null) return "not available";
  if (item.key === "paper_days") return `${item.value} days`;
  if (item.key === "paper_net_result") return fmtMoney(item.value);
  if (item.key === "paper_drawdown") {
    return `${fmtPercent(item.value)}${item.limit != null ? ` (limit ${fmtPercent(item.limit)})` : " (no backtest)"}`;
  }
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
  // Kraken spot margin (6.2.2, AT-12).
  const goesShort = Boolean(strategy) && strategy.principle !== "rule_based";
  const amountNumber = Number(amount);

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
  const lossMoney = (pct) => (Number.isFinite(Number(pct)) ? fmtMoney((amountNumber * Number(pct)) / 100) : "—");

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
            New live session <span className="ts-live-badge">Real money</span>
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
                <div className="ts-callout ts-callout--amber">
                  Going live from paper session #{paperSession.id}: same strategy, compared with its results.
                </div>
              )}

              <label className="ts-field">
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
                <p className="lt-muted">
                  {formatPrinciple(strategy.principle)} · {marketName(strategy, currencies)} · {strategy.timeframe}
                </p>
              )}
              {goesShort && (
                <div className="ts-callout ts-callout--amber">
                  This strategy can go short. Longs are bought on the spot market; a short is opened with Kraken spot
                  margin (leverage 2, never larger than the session amount)
                  {strategy.crypto2 != null ? ", so in pairs trading the short leg uses margin" : ""}. Margin
                  must be enabled on your Kraken account.
                </div>
              )}

              <label className="lt-field">
                <span>Amount for this session (USD)</span>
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
              <span className="ts-caps ts-caps--teal">Costs at your fee tier</span>
              <dl className="lt-facts">
                <div>
                  <dt>Your taker fee on Kraken</dt>
                  <dd>{fmtPercent(costs.taker_fee_pct, 3)}</dd>
                </div>
                <div>
                  <dt>Slippage assumption</dt>
                  <dd>{fmtPercent(costs.slippage_pct, 3)}</dd>
                </div>
                <div>
                  <dt>Round trip (buy and sell)</dt>
                  <dd>{fmtPercent(costs.round_trip_cost_pct, 3)}</dd>
                </div>
                <div>
                  <dt>Warning below a gross return per trade of</dt>
                  <dd>{fmtPercent(costs.warning_threshold_pct, 3)}</dd>
                </div>
              </dl>
              <p className="lt-muted">
                A trade only makes money when it earns more than the round-trip costs. The fee falls as your 30-day
                volume on Kraken grows.
              </p>

              {margin?.used && (
                <>
                  <span className="ts-caps ts-caps--teal">Extra costs of a short · spot margin</span>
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
                  <p className="lt-muted">
                    Kraken charges these on top of the taker fee, on the value of the short. They are paid while the
                    short is open, so they grow with time. Backtests and Paper Trading count them too.
                  </p>
                </>
              )}

              <span className="ts-caps ts-caps--teal">Limits · checked before every order</span>
              <div className="lt-limits">
                {LIMIT_FIELDS.map((field) => (
                  <label key={field.key} className="lt-field">
                    <span>
                      {field.label} ({field.unit})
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
              <p className="lt-muted">
                At a loss limit or unusual behaviour the session pauses; a pause never sells the position.
              </p>
            </>
          )}

          {step === 3 && preview && (
            <>
              <span className="ts-caps ts-caps--amber">Paper Trading results</span>
              {paper ? (
                <dl className="lt-facts">
                  <div>
                    <dt>Paper session</dt>
                    <dd>#{paper.session_id}</dd>
                  </div>
                  <div>
                    <dt>Net result</dt>
                    <dd>{fmtMoney(paper.net_result)}</dd>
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
                <p className="lt-muted">This strategy has no Paper Trading session yet.</p>
              )}
              <p className="lt-muted">
                Paper Trading mainly tests that the system works. The number of trades is usually too small to prove a
                strategy is profitable, and live results will differ. Past results are no forecast.
              </p>

              <span className="ts-caps ts-caps--amber">Checklist</span>
              <ul className="lt-checklist">
                {preview.checklist.map((item) => (
                  <li key={item.key} className={item.passed ? "is-passed" : "is-failed"}>
                    <span>
                      {item.passed ? "✓" : "!"} {item.label}: <b>{fmtValue(item)}</b>
                    </span>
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
                  <b>{fmtMoney(amountNumber)}</b> of real money on your Kraken account. Maximum loss before the
                  session pauses: {fmtMoney(preview.max_loss?.daily)} per day, {fmtMoney(preview.max_loss?.session)} in
                  total.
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
          <span>{step === 3 ? "Starting asks for a 2FA code." : "Nothing is traded until you confirm."}</span>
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
              <button type="button" className="sf-button ts-button--teal" onClick={() => setStep(3)}>
                Next →
              </button>
            )}
            {step === 3 && (
              <button
                type="button"
                className="sf-button lt-start-button"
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
