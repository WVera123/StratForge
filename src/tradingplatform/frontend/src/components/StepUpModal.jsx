import { useState } from "react";

import { CodeInput } from "./AccountSettings";

// Asks for a 2FA code before an action with real money (AUTH-06).
export default function StepUpModal({ open, error, verifying, confirm, cancel, action = "continue" }) {
  const [code, setCode] = useState("");

  if (!open) return null;

  const submit = async (event) => {
    event.preventDefault();
    await confirm(code.trim());
    setCode("");
  };

  return (
    <div
      className="sf-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !verifying) cancel();
      }}
    >
      <form className="sf-modal" role="dialog" aria-modal="true" aria-labelledby="step-up-title" onSubmit={submit}>
        <h2 id="step-up-title">Confirm with your 2FA code</h2>
        <p>
          This action involves real money. Enter the code from your authenticator app to {action}. You won't be asked
          again for 10 minutes.
        </p>

        <CodeInput id="step-up-code" value={code} onChange={setCode} />

        {error && (
          <div className="sf-alert sf-alert--error" role="alert">
            {error}
          </div>
        )}

        <div className="sf-modal__actions">
          <button type="button" className="sf-button sf-button--secondary" onClick={cancel} disabled={verifying}>
            Cancel
          </button>
          <button type="submit" className="sf-button sf-button--primary" disabled={verifying || !code.trim()}>
            {verifying ? "Checking…" : "Confirm"}
          </button>
        </div>
      </form>
    </div>
  );
}
