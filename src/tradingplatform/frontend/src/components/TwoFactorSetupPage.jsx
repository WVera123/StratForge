import "../css/auth.css";
import { TwoFactorCard } from "./AccountSettings";
import { useAuth } from "../hooks/useAuth";

// Two-step verification is mandatory. An account without it is logged in,
// but the backend refuses everything except the 2FA setup until it is done.
export default function TwoFactorSetupPage() {
  const { user, reloadUser, logout } = useAuth();

  return (
    <div className="auth-page">
      <div className="auth-setup">
        <div className="auth-brand">
          <span className="logo-mark">F</span>
          <span className="logo-word">STRATFORGE</span>
        </div>

        <h1 className="auth-title">Set up two-step verification</h1>
        <p className="auth-subtitle">
          Hi {user?.name}. Before you can use StratForge, link an authenticator app to your account. You only have
          to do this once.
        </p>

        <TwoFactorCard user={user} onChanged={reloadUser} />

        <p className="auth-switch">
          <button type="button" className="sf-link sf-link--plain" onClick={logout}>
            Log out
          </button>
        </p>
      </div>
    </div>
  );
}
