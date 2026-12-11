import { useState } from "react";

import { fmtDateTime } from "../sessions/sessionUtils";

// The rights a key needs (research document 6.3.6), as named on Kraken.
const REQUIRED_RIGHTS = [
  "Query Funds",
  "Query Open Orders & Trades",
  "Query Closed Orders & Trades",
  "Create & Modify Orders",
  "Cancel & Close Orders",
  "Access WebSockets API",
];

const KRAKEN_API_SETTINGS = "https://www.kraken.com/u/security/api";

// Steps 1 to 3 of the user flow (8.7): explanation, creating a key on Kraken
// and linking it with a 2FA code. The secret is sent once and never shown again.
export function LinkKrakenAccount({ api, withStepUp, onLinked }) {
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [missing, setMissing] = useState([]);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMissing([]);

    try {
      const status = await withStepUp(() =>
        api("/live-trading/account", {
          method: "POST",
          body: JSON.stringify({ api_key: apiKey.trim(), api_secret: apiSecret.trim() }),
        })
      );
      setApiKey("");
      setApiSecret("");
      onLinked(status);
    } catch (e) {
      if (!e?.cancelled) {
        setError(e.message || "The key could not be linked.");
        setMissing(e.detail?.missing_permissions ?? []);
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="sf-card ts-module lt-link">
      <div className="lt-link__explain">
        <span className="ts-caps ts-caps--indigo">Step 1 · Create a key on Kraken</span>
        <h2>Link your Kraken account</h2>
        <p>
          Automated Trading places real orders on your own Kraken account with an API key. Create a key in{" "}
          <a href={KRAKEN_API_SETTINGS} target="_blank" rel="noreferrer">
            Kraken › Settings › API
          </a>{" "}
          with exactly these rights:
        </p>
        <ul className="lt-rights">
          {REQUIRED_RIGHTS.map((right) => (
            <li key={right} className={missing.includes(right) ? "is-missing" : undefined}>
              ✓ {right}
            </li>
          ))}
          <li className="lt-rights__never">✕ Never “Withdraw Funds”: such a key is refused.</li>
        </ul>
        <p className="lt-muted">
          Restrict the key to the IP address of the StratForge server if Kraken offers it. The key is encrypted at
          once; only the worker that places your orders can decrypt it. Afterwards only its last four characters are
          shown.
        </p>
      </div>

      <form className="lt-link__form" onSubmit={submit}>
        <span className="ts-caps ts-caps--teal">Step 2 · Link it</span>
        <label className="lt-field">
          <span>API key</span>
          <input value={apiKey} onChange={(e) => setApiKey(e.target.value)} autoComplete="off" required />
        </label>
        <label className="lt-field">
          <span>Private key</span>
          <input
            type="password"
            value={apiSecret}
            onChange={(e) => setApiSecret(e.target.value)}
            autoComplete="off"
            required
          />
        </label>

        {error && (
          <div className="sf-alert sf-alert--error" role="alert">
            {error}
            {missing.length > 0 && <> Missing: {missing.join(", ")}.</>}
          </div>
        )}

        <button type="submit" className="sf-button sf-button--primary" disabled={saving || !apiKey || !apiSecret}>
          {saving ? "Checking the key with Kraken…" : "Link account (asks for a 2FA code)"}
        </button>
      </form>
    </section>
  );
}

// The linked account in short, with unlinking.
export function LinkedAccount({ account, api, onUnlinked }) {
  const [busy, setBusy] = useState(false);
  const [advice, setAdvice] = useState("");

  const unlink = async () => {
    if (!window.confirm("Unlink this Kraken key? Live sessions can no longer place or follow orders.")) return;

    setBusy(true);
    try {
      const result = await api("/live-trading/account", { method: "DELETE" });
      setAdvice(result?.advice ?? "");
      onUnlinked();
    } catch (e) {
      setAdvice(e.message || "The key could not be unlinked.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="lt-account">
      <span>
        Kraken key <b>••••{account.key_suffix}</b> · linked {fmtDateTime(account.linked_at)}
      </span>
      <button type="button" className="ts-link ts-link--pink" onClick={unlink} disabled={busy}>
        Unlink
      </button>
      {advice && <span className="lt-muted">{advice}</span>}
    </div>
  );
}
