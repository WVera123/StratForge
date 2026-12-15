import { useState } from "react";

import { fmtDateTime } from "../sessions/sessionUtils";

// What the user can do on Kraken when StratForge itself can not act (6.5.4).
export function KrakenSelfHelp() {
  return (
    <ul className="lt-selfhelp">
      <li>Cancel open orders on Kraken.</li>
      <li>Sell the positions on Kraken yourself.</li>
      <li>As a last resort, revoke the API key on Kraken: that always stops StratForge.</li>
    </ul>
  );
}

// The emergency stop never waits for a 2FA code, only for a confirmation
// (6.5.4). The API sets a flag in the database, so it also works when the
// worker is down; the worker then cancels the orders and, at level 2, sells.
export function EmergencyStopButton({ api, workerAlive, onDone, disabled }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const stop = async (level) => {
    setBusy(true);
    setError("");

    try {
      await api("/live-trading/emergency-stop", {
        method: "POST",
        body: JSON.stringify({ level, confirm: true }),
      });
      setOpen(false);
      onDone();
    } catch (e) {
      setError(e.message || "The emergency stop failed. Use the steps on Kraken below.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button
        type="button"
        className="sf-button sf-button--danger"
        onClick={() => setOpen(true)}
        disabled={disabled}
      >
        Emergency stop
      </button>

      {open && (
        <div
          className="sf-modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !busy) setOpen(false);
          }}
        >
          <div className="sf-modal lt-emergency" role="dialog" aria-modal="true" aria-labelledby="emergency-title">
            <div className="sf-modal__icon sf-modal__icon--danger">!</div>
            <h2 id="emergency-title">Emergency stop for all live sessions</h2>

            <div className="lt-emergency__levels">
              <button type="button" className="lt-emergency__level" onClick={() => stop(1)} disabled={busy}>
                <strong>1 · Stop</strong>
                <span>No new orders, and open orders are canceled. Positions stay open.</span>
              </button>
              <button
                type="button"
                className="lt-emergency__level lt-emergency__level--sell"
                onClick={() => stop(2)}
                disabled={busy}
              >
                <strong>2 · Stop and close</strong>
                <span>
                  Also <b>closes the position of every live session</b> with a market order, at the current price:
                  a long is sold, a short is bought back.
                </span>
              </button>
            </div>

            {!workerAlive && (
              <div className="sf-alert sf-alert--error">
                The worker is not running, so orders can not be canceled or sold until it is back. The stop is saved
                and runs as soon as the worker starts. Meanwhile, on Kraken:
                <KrakenSelfHelp />
              </div>
            )}

            {error && (
              <div className="sf-alert sf-alert--error" role="alert">
                {error}
              </div>
            )}

            <div className="sf-modal__actions">
              <button type="button" className="sf-button sf-button--secondary" onClick={() => setOpen(false)} disabled={busy}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// Shown while the emergency stop is active. Clearing it asks for a 2FA code;
// the sessions become paused and are resumed one by one (6.5.3).
export function EmergencyBanner({ emergency, api, withStepUp, onCleared }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const clear = async () => {
    setBusy(true);
    setError("");

    try {
      await withStepUp(() => api("/live-trading/emergency-stop", { method: "DELETE" }));
      onCleared();
    } catch (e) {
      if (!e?.cancelled) setError(e.message || "The emergency stop could not be cleared.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="sf-alert sf-alert--warning lt-banner" role="alert">
      <div>
        <strong>
          Emergency stop level {emergency.level} is active
          {emergency.since && <> since {fmtDateTime(emergency.since)}</>}.
        </strong>
        <span>
          {emergency.level === 2
            ? "No new orders; open orders are canceled and the positions are closed."
            : "No new orders; open orders are canceled. Positions stay open."}{" "}
          New sessions can't start until it is cleared.
        </span>
        {error && <span className="lt-banner__error">{error}</span>}
      </div>
      <button type="button" className="sf-button sf-button--secondary" onClick={clear} disabled={busy}>
        {busy ? "Clearing…" : "Clear emergency stop"}
      </button>
    </div>
  );
}
