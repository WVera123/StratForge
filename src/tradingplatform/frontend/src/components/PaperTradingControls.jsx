import React from "react";

export default function PaperTradingControls({ status, session, onStart, onPause, onResume, onStop }) {
  const normalized = String(status ?? "not_started").toLowerCase();
  const running = normalized === "running" || normalized === "active";
  const paused = normalized === "paused";
  const terminal = ["stopped", "completed", "failed"].includes(normalized);
  const started = running || paused || terminal;

  return (
    <section className="sf-card paper-controls">
      <div className="paper-controls__copy">
        <span className="paper-controls__label">SESSION CONTROL</span>
        <strong>{running ? "Your strategy is running" : paused ? "Session is paused" : terminal ? "This session has ended" : "Ready to start paper trading?"}</strong>
        <span>{session?.started_at ? `Started ${new Date(session.started_at).toLocaleString()}` : "Start a session to begin monitoring strategy signals."}</span>
      </div>
      <div className="paper-controls__actions">
        {!started && <button className="sf-button sf-button--primary" onClick={onStart} disabled={!onStart}>Start session</button>}
        {running && <button className="sf-button sf-button--secondary" onClick={onPause} disabled={!onPause}>Pause</button>}
        {paused && <button className="sf-button sf-button--primary" onClick={onResume} disabled={!onResume}>Resume</button>}
        {(running || paused) && <button className="sf-button sf-button--danger-outline" onClick={onStop} disabled={!onStop}>Stop session</button>}
      </div>
    </section>
  );
}
