import { useEffect, useState } from "react";

import "../css/settings.css";
import { account } from "../helpers/auth";
import { useAuth } from "../hooks/useAuth";

const MIN_PASSWORD_LENGTH = 8;

function StatusMessage({ error, success }) {
  if (error) {
    return (
      <p className="sf-alert sf-alert--error" role="alert">
        {error}
      </p>
    );
  }

  if (success) {
    return <p className="sf-alert sf-alert--success">{success}</p>;
  }

  return null;
}

export function CodeInput({ id, value, onChange, label = "Code from your authenticator app" }) {
  return (
    <div className="form-group">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        inputMode="text"
        autoComplete="one-time-code"
        placeholder="123456 or a recovery code"
        maxLength={12}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        required
      />
    </div>
  );
}

function RecoveryCodes({ codes, onDone }) {
  const [copied, setCopied] = useState(false);
  const text = codes.join("\n");

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  function download() {
    const blob = new Blob(
      [`StratForge recovery codes\nEach code can be used once if you lose access to your authenticator app.\n\n${text}\n`],
      { type: "text/plain" }
    );
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "stratforge-recovery-codes.txt";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="account-recovery">
      <p className="account-text">
        <strong>Save these recovery codes now.</strong> They are shown only once. If you lose your phone, each code
        lets you log in one time. Keep them somewhere safe, such as a password manager.
      </p>
      <ol className="account-recovery-list">
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ol>
      <div className="account-actions">
        <button type="button" className="sf-button sf-button--secondary" onClick={copy}>
          {copied ? "Copied" : "Copy"}
        </button>
        <button type="button" className="sf-button sf-button--secondary" onClick={download}>
          Download .txt
        </button>
        <button type="button" className="sf-button sf-button--primary" onClick={onDone}>
          I have saved them
        </button>
      </div>
    </div>
  );
}

function PasswordCard({ twoFactorEnabled }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [repeatPassword, setRepeatPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (newPassword !== repeatPassword) {
      setError("The new passwords do not match.");
      return;
    }

    setBusy(true);

    try {
      await account.changePassword(currentPassword, newPassword, twoFactorEnabled ? code.trim() : null);
      setCurrentPassword("");
      setNewPassword("");
      setRepeatPassword("");
      setCode("");
      setSuccess("Password changed. Other devices have been logged out.");
    } catch (changeError) {
      setError(changeError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="sf-card settings-card">
      <div className="settings-card-header">
        <h2>Change password</h2>
      </div>
      <form onSubmit={handleSubmit}>
        <div className="settings-grid">
          <div className="form-group account-span">
            <label htmlFor="currentPassword">Current password</label>
            <input
              id="currentPassword"
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="newPassword">New password</label>
            <input
              id="newPassword"
              type="password"
              autoComplete="new-password"
              minLength={MIN_PASSWORD_LENGTH}
              maxLength={128}
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              required
            />
            <small>At least {MIN_PASSWORD_LENGTH} characters. A longer passphrase is stronger.</small>
          </div>
          <div className="form-group">
            <label htmlFor="repeatNewPassword">Repeat new password</label>
            <input
              id="repeatNewPassword"
              type="password"
              autoComplete="new-password"
              maxLength={128}
              value={repeatPassword}
              onChange={(event) => setRepeatPassword(event.target.value)}
              required
            />
          </div>
          {twoFactorEnabled && (
            <div className="account-span">
              <CodeInput id="passwordCode" value={code} onChange={setCode} />
            </div>
          )}
        </div>
        <StatusMessage error={error} success={success} />
        <div className="account-actions">
          <button type="submit" className="sf-button sf-button--primary" disabled={busy}>
            {busy ? "Saving…" : "Change password"}
          </button>
        </div>
      </form>
    </section>
  );
}

export function TwoFactorCard({ user, onChanged }) {
  const [mode, setMode] = useState("idle");
  const [setup, setSetup] = useState(null);
  const [code, setCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function reset(nextMode = "idle") {
    setMode(nextMode);
    setCode("");
    setError("");
  }

  async function run(action) {
    setBusy(true);
    setError("");
    setSuccess("");

    try {
      await action();
    } catch (actionError) {
      setError(actionError.message);
      setCode("");
    } finally {
      setBusy(false);
    }
  }

  const startSetup = () =>
    run(async () => {
      setSetup(await account.startTwoFactorSetup());
      reset("setup");
    });

  const confirmSetup = (event) => {
    event.preventDefault();
    run(async () => {
      const codes = await account.enableTwoFactor(code.trim());
      setRecoveryCodes(codes);
      setSetup(null);
      reset("codes");
    });
  };

  // The profile is reloaded only after the codes are saved: during the
  // mandatory first setup, a reload would open the app and hide the codes.
  const finishCodes = () =>
    run(async () => {
      reset("idle");
      await onChanged();
    });

  const regenerate = (event) => {
    event.preventDefault();
    run(async () => {
      setRecoveryCodes(await account.regenerateRecoveryCodes(code.trim()));
      reset("codes");
    });
  };

  const enabled = user?.two_factor_enabled;

  return (
    <section className="sf-card settings-card">
      <div className="settings-card-header account-card-header">
        <h2>Two-step verification</h2>
        <span className={`sf-pill ${enabled ? "sf-pill--info" : ""}`}>{enabled ? "On" : "Off"}</span>
      </div>

      {mode === "codes" && <RecoveryCodes codes={recoveryCodes} onDone={finishCodes} />}

      {mode === "idle" && !enabled && (
        <>
          <p className="account-text">
            Two-step verification is required for every StratForge account. After your password you enter a
            6-digit code from an authenticator app, such as Google Authenticator or Microsoft Authenticator.
          </p>
          <StatusMessage error={error} success={success} />
          <div className="account-actions">
            <button type="button" className="sf-button sf-button--primary" onClick={startSetup} disabled={busy}>
              {busy ? "Preparing…" : "Set up two-step verification"}
            </button>
          </div>
        </>
      )}

      {mode === "setup" && setup && (
        <form onSubmit={confirmSetup}>
          <ol className="account-steps">
            <li>Open your authenticator app and add a new account.</li>
            <li>Scan this QR code, or enter the key below by hand.</li>
          </ol>
          <div className="account-qr-row">
            <img
              className="account-qr"
              alt="QR code for your authenticator app"
              src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setup.qr_svg)}`}
            />
            <div className="account-secret">
              <span className="sf-label">Setup key</span>
              <code>{setup.secret.match(/.{1,4}/g).join(" ")}</code>
            </div>
          </div>
          <ol className="account-steps" start={3}>
            <li>Enter the 6-digit code the app shows to confirm.</li>
          </ol>
          <div className="form-group account-code-group">
            <label htmlFor="setupCode">Code</label>
            <input
              id="setupCode"
              className="account-code-input"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              placeholder="123456"
              maxLength={6}
              value={code}
              onChange={(event) => setCode(event.target.value)}
              required
            />
          </div>
          <StatusMessage error={error} />
          <div className="account-actions">
            <button type="submit" className="sf-button sf-button--primary" disabled={busy}>
              {busy ? "Checking…" : "Turn on"}
            </button>
            <button type="button" className="sf-button sf-button--secondary" onClick={() => reset("idle")}>
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === "idle" && enabled && (
        <>
          <p className="account-text">
            Logging in requires a code from your authenticator app.{" "}
            {user.recovery_codes_left != null && (
              <>
                You have <strong>{user.recovery_codes_left}</strong> unused recovery{" "}
                {user.recovery_codes_left === 1 ? "code" : "codes"} left.
              </>
            )}
          </p>
          <StatusMessage error={error} success={success} />
          <div className="account-actions">
            <button type="button" className="sf-button sf-button--secondary" onClick={() => reset("regenerate")}>
              New recovery codes
            </button>
          </div>
        </>
      )}

      {mode === "regenerate" && (
        <form onSubmit={regenerate}>
          <p className="account-text">Your old recovery codes stop working as soon as new ones are created.</p>
          <CodeInput id="regenerateCode" value={code} onChange={setCode} />
          <StatusMessage error={error} />
          <div className="account-actions">
            <button type="submit" className="sf-button sf-button--primary" disabled={busy}>
              {busy ? "Creating…" : "Create new codes"}
            </button>
            <button type="button" className="sf-button sf-button--secondary" onClick={() => reset("idle")}>
              Cancel
            </button>
          </div>
        </form>
      )}

    </section>
  );
}

export default function AccountSettings() {
  const { user, logout, reloadUser } = useAuth();
  const [loadError, setLoadError] = useState("");

  // The login response has no recovery-code count, so load the full profile once.
  useEffect(() => {
    reloadUser().catch((error) => setLoadError(error.message));
  }, [reloadUser]);

  return (
    <>
      <section className="sf-card settings-card">
        <div className="settings-card-header">
          <h2>Account</h2>
        </div>
        <div className="account-profile">
          <span className="account-avatar" aria-hidden="true">
            {(user?.name || "?").trim().charAt(0).toUpperCase()}
          </span>
          <div className="account-identity">
            <strong>{user?.name}</strong>
            <span>{user?.email}</span>
          </div>
          <button type="button" className="sf-button sf-button--secondary account-logout" onClick={logout}>
            Log out
          </button>
        </div>
        {loadError && <StatusMessage error={loadError} />}
      </section>

      <TwoFactorCard user={user} onChanged={reloadUser} />
      <PasswordCard twoFactorEnabled={Boolean(user?.two_factor_enabled)} />
    </>
  );
}
