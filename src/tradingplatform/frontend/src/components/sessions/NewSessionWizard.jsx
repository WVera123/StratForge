import React, { useEffect, useMemo, useState } from "react";

import InfoTip from "../InfoTip";
import { formatRuleSentences } from "../StrategyLogicSummary";
import {
  TIPS,
  TIMEFRAME_WORDS,
  describeSizing,
  describeSpread,
  fmtMoney,
  fmtPercent,
  formatCountdown,
  formatPrinciple,
  formatUtcTime,
  getConfig,
  getId,
  getStrategyName,
  marketName,
  nextCandleClose,
  normalizeAssumptions,
} from "./sessionUtils";

const STEPS = [
  { n: "01", label: "Strategy", tone: "indigo" },
  { n: "02", label: "Assumptions", tone: "teal" },
  { n: "03", label: "Review & start", tone: "amber" },
];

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

// Modal that guides the user through starting a paper-trading session:
// 1. choose a saved strategy, 2. check the (read-only) execution assumptions,
// 3. review in plain language what will happen, then start.
// Mounted only while open, so every opening starts at step 1 with fresh state.
export default function NewSessionWizard({
  strategies = [],
  strategiesLoading,
  strategiesError,
  currencies = [],
  loadSettings,
  starting,
  error,
  onStart,
  onClose,
  onOpenSettings,
  onCreateStrategy,
}) {
  const [step, setStep] = useState(1);
  const [strategyId, setStrategyId] = useState("");
  const [settings, setSettings] = useState(null);
  const [settingsError, setSettingsError] = useState("");

  useEffect(() => {
    let cancelled = false;

    loadSettings()
      .then((data) => {
        if (!cancelled) setSettings(data ?? {});
      })
      .catch((e) => {
        if (!cancelled) setSettingsError(e?.message || "Could not load your settings.");
      });

    return () => {
      cancelled = true;
    };
  }, [loadSettings]);

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape" && !starting) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [starting, onClose]);

  const strategy = useMemo(
    () => strategies.find((s) => String(getId(s)) === String(strategyId)) ?? null,
    [strategies, strategyId]
  );

  // Sizing and allocation come from the strategy (as set in its backtest), the rest from Settings.
  const assumptions = useMemo(() => {
    const base = normalizeAssumptions(settings ?? {}, { allocationIsFraction: false });
    if (strategy?.position_allocation != null) base.allocationPct = Number(strategy.position_allocation) * 100;
    if (strategy?.position_sizing) base.positionSizing = String(strategy.position_sizing);
    return base;
  }, [settings, strategy]);

  const config = Object.entries(getConfig(strategy)).filter(([, v]) => v !== undefined && v !== null);
  const ruleSentences = formatRuleSentences(getConfig(strategy).tokens);
  const timeframe = strategy?.timeframe;
  const market = marketName(strategy, currencies);
  const firstEvaluation = timeframe ? nextCandleClose(timeframe) : null;

  const rows = [
    { label: "Starting capital", value: fmtMoney(assumptions.initialCapital), text: "Virtual money for this session only.", tip: TIPS.capital },
    { label: "Taker fee", value: fmtPercent(assumptions.takerFee, 3), text: "Charged on every simulated fill, like on Kraken.", tip: TIPS.takerFee },
    { label: "Slippage", value: fmtPercent(assumptions.slippage, 3), text: "Extra price paid on top of the bid/ask.", tip: TIPS.slippage },
    { label: "Spread", value: assumptions.spreadMode === "fixed" ? "Fixed" : "Observed", text: describeSpread(assumptions), tip: TIPS.spread },
    { label: "Sizing / allocation", value: describeSizing(assumptions).replace(" sizing", ""), text: "How much of the capital each trade uses, as set in the strategy's backtest.", tip: TIPS.sizing },
  ];

  const footer = {
    1: "Next: check the execution assumptions.",
    2: "Next: review what will happen, then start.",
    3: "Next: monitor the session live on this page.",
  }[step];

  return (
    <div
      className="sf-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !starting) onClose();
      }}
    >
      <div className="sf-modal ts-wizard" role="dialog" aria-modal="true" aria-labelledby="ts-wizard-title">
        <div className="ts-wizard__head">
          <h2 id="ts-wizard-title">New paper-trading session</h2>
          <button type="button" className="ts-wizard__close" aria-label="Close" onClick={onClose} disabled={starting}>
            ×
          </button>
        </div>

        <Stepper step={step} />

        <div className="ts-wizard__body">
          {step === 1 && (
            <>
              <span className="ts-caps ts-caps--indigo">Strategy</span>
              <div className="ts-wizard__strategy">
                <label className="ts-field">
                  <span>Saved strategy</span>
                  <select
                    value={strategyId}
                    onChange={(e) => setStrategyId(e.target.value)}
                    disabled={strategiesLoading}
                  >
                    <option value="">
                      {strategiesLoading ? "Loading strategies…" : "Choose a strategy"}
                    </option>
                    {strategies.map((item) => (
                      <option key={getId(item)} value={getId(item)}>
                        {getStrategyName(item)}
                      </option>
                    ))}
                  </select>
                </label>

                {strategy ? (
                  <div className="ts-preview">
                    <div className="ts-preview__top">
                      <strong>
                        {formatPrinciple(strategy.principle)} · {market} · {timeframe}
                      </strong>
                      <span className="ts-caps ts-caps--indigo">Same code as backtest</span>
                    </div>
                    {ruleSentences.length > 0 ? (
                      ruleSentences.map((sentence, index) => <p key={index}>{sentence}</p>)
                    ) : config.length > 0 ? (
                      <p>
                        {config
                          .map(([key, value]) => `${key.replaceAll("_", " ")} ${typeof value === "object" ? JSON.stringify(value) : value}`)
                          .join(" · ")}
                      </p>
                    ) : (
                      <p>No additional parameters.</p>
                    )}
                    <p>Uses exactly the same strategy code as your backtest.</p>
                  </div>
                ) : (
                  <div className="ts-preview ts-preview--empty">
                    <p>Pick the strategy you want to test on live market data. You'll see its market, timeframe and parameters here.</p>
                  </div>
                )}
              </div>

              {strategiesError && <div className="sf-alert sf-alert--error">{strategiesError}</div>}

              {!strategiesLoading && strategies.length === 0 && (
                <button type="button" className="ts-link" onClick={onCreateStrategy}>
                  + No strategies yet? Create one in the Strategy workspace →
                </button>
              )}
            </>
          )}

          {step === 2 && (
            <>
              <span className="ts-caps ts-caps--teal">Execution assumptions</span>
              <p className="ts-wizard__lead">These values decide how realistic the simulation is.</p>

              {settingsError && <div className="sf-alert sf-alert--error">{settingsError}</div>}
              {!settings && !settingsError && <p className="ts-wizard__lead">Loading your settings…</p>}

              {settings && (
                <dl className="ts-assumption-list">
                  {rows.map((row) => (
                    <div key={row.label}>
                      <dt>
                        {row.label} <InfoTip text={row.tip} />
                      </dt>
                      <dd className="ts-assumption-list__value">{row.value}</dd>
                      <dd>{row.text}</dd>
                    </div>
                  ))}
                </dl>
              )}

              <div className="ts-infobar">
                <span>Copied into the session when it starts. Later changes in Settings don't affect it.</span>
              </div>
            </>
          )}

          {step === 3 && strategy && (
            <>
              <span className="ts-caps ts-caps--amber">Review & start</span>
              <div className="ts-review">
                <p>
                  Every time a {TIMEFRAME_WORDS[timeframe] ?? timeframe} {market} candle closes,{" "}
                  <b>{getStrategyName(strategy)}</b> is evaluated. On a signal, a virtual market order fills at the
                  ask (buy) or bid (sell), plus {fmtPercent(assumptions.slippage, 3)} slippage and a{" "}
                  {fmtPercent(assumptions.takerFee, 3)} fee. You start with {fmtMoney(assumptions.initialCapital)} of
                  virtual capital.
                </p>
                <p>
                  <b>No real orders are sent to Kraken.</b>
                </p>
              </div>
              {firstEvaluation && (
                <div className="ts-callout ts-callout--amber">
                  First evaluation: {formatUtcTime(firstEvaluation.close, timeframe)} (in{" "}
                  {formatCountdown(firstEvaluation.remainingMs)})
                </div>
              )}
              {error && <div className="sf-alert sf-alert--error">{error}</div>}
            </>
          )}
        </div>

        <div className="ts-wizard__foot">
          <span>{footer}</span>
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

            {step < 3 ? (
              <button
                type="button"
                className={`sf-button ${step === 2 ? "ts-button--teal" : "sf-button--primary"}`}
                onClick={() => setStep(step + 1)}
                disabled={(step === 1 && !strategy) || (step === 2 && !settings)}
              >
                Next →
              </button>
            ) : (
              <button
                type="button"
                className="sf-button ts-button--amber"
                onClick={() => onStart(getId(strategy))}
                disabled={starting || !strategy}
              >
                {starting ? "Starting…" : "Start session"}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
