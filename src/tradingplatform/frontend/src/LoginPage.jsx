import { useState } from "react";

import "./css/auth.css";
import { useAuth } from "./hooks/useAuth";

const MIN_PASSWORD_LENGTH = 8;

export default function LoginPage() {
  const { login, verifyCode, register, notice } = useAuth();

  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [repeatPassword, setRepeatPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [mfaToken, setMfaToken] = useState("");
  const [code, setCode] = useState("");
  const [useRecoveryCode, setUseRecoveryCode] = useState(false);

  const isRegister = mode === "register";

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setPassword("");
    setRepeatPassword("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (isRegister && password !== repeatPassword) {
      setError("The passwords do not match.");
      return;
    }

    setSubmitting(true);

    try {
      if (isRegister) {
        await register(name.trim(), email.trim(), password);
      } else {
        const result = await login(email.trim(), password);

        if (result.mfaToken) {
          setMfaToken(result.mfaToken);
          setPassword("");
          setSubmitting(false);
        }
      }
    } catch (submitError) {
      setError(submitError.message);
      setSubmitting(false);
    }
  }

  async function handleCodeSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      await verifyCode(mfaToken, code.trim());
    } catch (codeError) {
      setError(codeError.message);
      setCode("");
      setSubmitting(false);

      if (/expired/i.test(codeError.message)) {
        setMfaToken("");
      }
    }
  }

  function cancelCodeStep() {
    setMfaToken("");
    setCode("");
    setError("");
    setUseRecoveryCode(false);
  }

  if (mfaToken) {
    return (
      <div className="auth-page">
        <div className="sf-card auth-card">
          <div className="auth-brand">
            <span className="logo-mark">F</span>
            <span className="logo-word">STRATFORGE</span>
          </div>

          <h1 className="auth-title">Two-step verification</h1>
          <p className="auth-subtitle">
            {useRecoveryCode
              ? "Enter one of the recovery codes you saved when you turned on two-step verification. Each code works once."
              : "Open your authenticator app and enter the 6-digit code for StratForge."}
          </p>

          {error && (
            <div className="sf-alert sf-alert--error" role="alert">
              {error}
            </div>
          )}

          <form className="auth-form" onSubmit={handleCodeSubmit}>
            <label className="sf-field">
              <span>{useRecoveryCode ? "Recovery code" : "Authentication code"}</span>
              <input
                key={useRecoveryCode ? "recovery" : "totp"}
                className={useRecoveryCode ? "" : "auth-code-input"}
                type="text"
                value={code}
                onChange={(event) => setCode(event.target.value)}
                inputMode={useRecoveryCode ? "text" : "numeric"}
                autoComplete="one-time-code"
                placeholder={useRecoveryCode ? "xxxxx-xxxxx" : "123456"}
                maxLength={useRecoveryCode ? 12 : 6}
                autoFocus
                required
              />
            </label>

            <button type="submit" className="sf-button sf-button--primary auth-submit" disabled={submitting}>
              {submitting ? "Checking…" : "Verify"}
            </button>
          </form>

          <p className="auth-switch">
            <button className="sf-link sf-link--plain"
              type="button"
              onClick={() => {
                setUseRecoveryCode((previous) => !previous);
                setCode("");
                setError("");
              }}
            >
              {useRecoveryCode ? "Use the authenticator app instead" : "Lost your phone? Use a recovery code"}
            </button>
          </p>
          <p className="auth-switch auth-switch-tight">
            <button className="sf-link sf-link--back" type="button" onClick={cancelCodeStep}>
              Back to login
            </button>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="sf-card auth-card">
        <div className="auth-brand">
          <span className="logo-mark">F</span>
          <span className="logo-word">STRATFORGE</span>
        </div>

        <h1 className="auth-title">{isRegister ? "Create your account" : "Log in"}</h1>
        <p className="auth-subtitle">
          {isRegister
            ? "Your strategies, backtests, paper-trading and automated-trading sessions are linked to this account."
            : "Welcome back. Log in to open your strategies and sessions."}
        </p>

        {notice && !error && <div className="sf-alert">{notice}</div>}
        {error && (
          <div className="sf-alert sf-alert--error" role="alert">
            {error}
          </div>
        )}

        <form className="auth-form" onSubmit={handleSubmit}>
          {isRegister && (
            <label className="sf-field">
              <span>Name</span>
              <input
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="name"
                maxLength={100}
                required
              />
            </label>
          )}

          <label className="sf-field">
            <span>Email address</span>
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              required
            />
          </label>

          <label className="sf-field">
            <span>Password</span>
            <div className="auth-password">
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete={isRegister ? "new-password" : "current-password"}
                minLength={isRegister ? MIN_PASSWORD_LENGTH : undefined}
                maxLength={128}
                required
              />
              <button
                type="button"
                className="sf-link sf-link--plain auth-show-password"
                onClick={() => setShowPassword((previous) => !previous)}
                aria-pressed={showPassword}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            {isRegister && (
              <small className="auth-hint">
                At least {MIN_PASSWORD_LENGTH} characters. A longer passphrase is stronger, for example
                "paper trading before real money". No special characters required. You set up two-step
                verification right after this step.
                {password.length > 0 && (
                  <span className={password.length >= MIN_PASSWORD_LENGTH ? "auth-hint-ok" : ""}>
                    {" "}
                    ({password.length}/{MIN_PASSWORD_LENGTH})
                  </span>
                )}
              </small>
            )}
          </label>

          {isRegister && (
            <label className="sf-field">
              <span>Repeat password</span>
              <input
                type={showPassword ? "text" : "password"}
                value={repeatPassword}
                onChange={(event) => setRepeatPassword(event.target.value)}
                autoComplete="new-password"
                maxLength={128}
                required
              />
            </label>
          )}

          <button type="submit" className="sf-button sf-button--primary auth-submit" disabled={submitting}>
            {submitting ? "Please wait…" : isRegister ? "Create account" : "Log in"}
          </button>
        </form>

        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "No account yet?"}{" "}
          <button className="sf-link" type="button" onClick={() => switchMode(isRegister ? "login" : "register")}>
            {isRegister ? "Log in" : "Create one"}
          </button>
        </p>
      </div>
    </div>
  );
}
