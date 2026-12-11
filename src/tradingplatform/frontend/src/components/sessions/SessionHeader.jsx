import React, { useEffect, useState } from "react";

import InfoTip from "../InfoTip";
import {
  TIPS,
  TIMEFRAME_WORDS,
  describeSizing,
  describeSpread,
  fmtDateTime,
  fmtMoney,
  fmtPercent,
  formatCountdown,
  formatPrinciple,
  formatUtcTime,
  nextCandleClose,
  normalizeAssumptions,
  statusTone,
} from "./sessionUtils";

// Ticks once per second while mounted, for the live countdown.
function useNow(enabled) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!enabled) return undefined;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [enabled]);

  return now;
}

function StatusExplainer({ session }) {
  const status = String(session.status);
  const timeframe = session.timeframe;
  const now = useNow(status === "running");

  if (status === "running") {
    const next = nextCandleClose(timeframe, now);

    return (
      <div className="ts-explainer ts-explainer--running" aria-live="polite">
        <p>
          Running: the strategy is evaluated every time a {TIMEFRAME_WORDS[timeframe] ?? timeframe} candle
          closes. When it gives a signal, a virtual market order is placed.
        </p>
        {next && (
          <div className="ts-explainer__countdown">
            <strong>
              Next evaluation in {formatCountdown(next.remainingMs)}
              <span> · {timeframe} candle closes at {formatUtcTime(next.close, timeframe)}</span>
            </strong>
            <span className="ts-progress" aria-hidden="true">
              <i style={{ width: `${Math.min(100, Math.max(0, next.progress * 100))}%` }} />
            </span>
          </div>
        )}
      </div>
    );
  }

  if (status === "paused") {
    return (
      <div className="ts-explainer ts-explainer--paused">
        <p>
          Paused: no new trades are placed. Open positions stay open and their value keeps updating.
        </p>
        <strong>No evaluations while paused. Resume to continue at the next candle close.</strong>
      </div>
    );
  }

  return (
    <div className="ts-explainer ts-explainer--stopped">
      <p>
        Ended {fmtDateTime(session.stopped_at)}. This result is frozen: open positions were closed at the bid/ask.
      </p>
      <strong>Run again starts a new session with the same strategy and the same saved assumptions.</strong>
    </div>
  );
}

export function AssumptionChips({ settings, onOpenSettings, note }) {
  const a = normalizeAssumptions(settings, { allocationIsFraction: true });

  const chips = [
    { label: `Capital: ${fmtMoney(a.initialCapital)}`, tip: TIPS.capital },
    { label: `Taker fee: ${fmtPercent(a.takerFee, 3)}`, tip: TIPS.takerFee },
    { label: `Maker fee: ${fmtPercent(a.makerFee, 3)}`, tip: TIPS.makerFee },
    { label: `Slippage: ${fmtPercent(a.slippage, 3)}`, tip: TIPS.slippage },
    { label: `Spread: ${describeSpread(a)}`, tip: TIPS.spread },
    { label: `Sizing: ${describeSizing(a)} allocation`, tip: TIPS.sizing}
  ];

  return (
    <div className="ts-assumptions">
      <span className="ts-caps ts-caps--teal">Execution assumptions · read-only</span>
      <div className="ts-chips">
        {chips.map((chip) => (
          <span className="ts-chip" key={chip.label}>
            {chip.label}
            <InfoTip text={chip.tip} />
          </span>
        ))}
      </div>
      <div className="ts-infobar">
        <span>{note}</span>
      </div>
    </div>
  );
}

export default function SessionHeader({
  session,
  name,
  market,
  busy,
  onPause,
  onResume,
  onStop,
  onRunAgain,
  onOpenSettings,
}) {
  const status = String(session.status);
  const started = session.started_at ?? session.created_at;

  return (
    <section className="sf-card ts-header">
      <div className="ts-header__top">
        <div>
          <div className="ts-header__title">
            <h2>{name}</h2>
            <span className={`ts-status ts-status--${statusTone(status)}`}>
              {status === "stopped" ? "Stopped · final result" : status}
            </span>
          </div>
          <p className="ts-header__meta">
            {market} · {session.timeframe} · {formatPrinciple(session.principle)} · started {fmtDateTime(started)}
            {session.parent_session_id && <> · run again of #{session.parent_session_id}</>}
          </p>
        </div>

        <div className="ts-header__actions">
          {status === "running" && (
            <button type="button" className="sf-button ts-button--pink-outline" onClick={onPause} disabled={busy}>
              Pause
            </button>
          )}
          {status === "paused" && (
            <button type="button" className="sf-button ts-button--pink" onClick={onResume} disabled={busy}>
              Resume
            </button>
          )}
          {(status === "running" || status === "paused") && (
            <button type="button" className="sf-button ts-button--pink-outline" onClick={onStop} disabled={busy}>
              Stop
            </button>
          )}
          {status === "stopped" && (
            <button type="button" className="sf-button ts-button--pink" onClick={onRunAgain} disabled={busy}>
              Run again ↻
            </button>
          )}
        </div>
      </div>

      <StatusExplainer session={session} />

      <AssumptionChips
        settings={session.settings}
        onOpenSettings={onOpenSettings}
        note="Copied from Settings when this session started. Later changes in Settings don't affect it."
      />
    </section>
  );
}
