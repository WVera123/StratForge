import React from "react";

import {
  ACTIVE_STATUSES,
  STATUS_LABELS,
  fmtDateTime,
  fmtSignedPct,
  getId,
  getStrategyName,
  marketName,
  sessionReturn,
  statusTone,
} from "./sessionUtils";

// Left column: the user's sessions, split into Active (running and paused)
// and History (stopped, final results).
export default function SessionList({
  sessions = [],
  strategies = [],
  currencies = [],
  selectedSessionId,
  tab,
  onTabChange,
  onSelect,
  onRunAgain,
  onNewSession,
  busy,
  activeStatuses = ACTIVE_STATUSES,
  fallbackName = "Paper session",
  ariaLabel = "Paper-trading sessions",
  live = false,
}) {
  const active = sessions.filter((s) => activeStatuses.includes(String(s.status)));
  const history = sessions.filter((s) => !activeStatuses.includes(String(s.status)));
  const visible = tab === "history" ? history : active;

  const nameOf = (session) => {
    const strategy = strategies.find((s) => String(getId(s)) === String(session.strategy_id));
    return session.strategy_name ?? (strategy ? getStrategyName(strategy) : fallbackName);
  };

  return (
    <aside className={`sf-card ts-list${live ? " ts-list--live" : ""}`} aria-label={ariaLabel}>
      <h2 className="ts-list__title">Sessions</h2>

      <div className="sf-tabs ts-list__tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "active"}
          className={tab === "active" ? "is-active" : ""}
          onClick={() => onTabChange("active")}
        >
          Active ({active.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "history"}
          className={tab === "history" ? "is-active" : ""}
          onClick={() => onTabChange("history")}
        >
          History ({history.length})
        </button>
      </div>

      {sessions.length === 0 ? (
        <div className="ts-list__empty">
          <span className="ts-caps">Getting started</span>
          <strong>No sessions yet.</strong>
          <span>
            {live
              ? "Start one from a strategy, or with Go live from a Paper Trading session."
              : "Start one in three short steps: choose a strategy, check the assumptions, start."}
          </span>
          <button type="button" className="sf-button sf-button--primary" onClick={onNewSession}>
            New session +
          </button>
        </div>
      ) : visible.length === 0 ? (
        <p className="ts-list__hint">
          {tab === "history"
            ? "Stopped sessions appear here with their final, frozen result."
            : live
              ? "No active live sessions. Start a new one."
              : "No active sessions. Start a new one, or run a stopped session again from History."}
        </p>
      ) : (
        <ul className="ts-list__items">
          {visible.map((session) => {
            const selected = String(session.id) === String(selectedSessionId);
            const ret = sessionReturn(session);
            const status = String(session.status);
            const shadowOf = session.shadow_of_session_id;

            return (
              <li key={session.id}>
                <button
                  type="button"
                  className={`ts-list__item${selected ? " is-selected" : ""}${status === "stopped" ? " is-stopped" : ""}`}
                  onClick={() => onSelect(session.id)}
                  aria-current={selected ? "true" : undefined}
                >
                  <span className="ts-list__row">
                    <strong>
                      {live && <span className="ts-live-badge">Live</span>}
                      {shadowOf != null && <span className="ts-shadow-badge">Shadow</span>}
                      {nameOf(session)} <small>#{session.id}</small>
                    </strong>
                    <b className={ret < 0 ? "ts-negative" : ""}>{fmtSignedPct(ret)}</b>
                  </span>

                  <span className="ts-list__meta">
                    {marketName(session, currencies)} · {session.timeframe}
                    {status === "stopped" && session.stopped_at && (
                      <> · ended {fmtDateTime(session.stopped_at)}</>
                    )}
                  </span>

                  <span className="ts-list__row">
                    <span className={`ts-status ts-status--${statusTone(status)}`}>
                      {status === "stopped" ? "Stopped · final" : STATUS_LABELS[status] ?? status}
                    </span>
                    {session.parent_session_id && (
                      <small className="ts-list__parent">Rerun of #{session.parent_session_id}</small>
                    )}
                    {shadowOf != null && (
                      <small className="ts-list__parent">Follows live #{shadowOf}</small>
                    )}
                  </span>
                </button>

                {status === "stopped" && !live && shadowOf == null && (
                  <button
                    type="button"
                    className="ts-link ts-link--pink ts-list__rerun"
                    onClick={() => onRunAgain(session.id)}
                    disabled={busy}
                  >
                    Run again ↻
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {sessions.length > 0 && tab === "active" && (
        <button type="button" className="ts-list__new" onClick={onNewSession}>
          New session +
        </button>
      )}
    </aside>
  );
}
