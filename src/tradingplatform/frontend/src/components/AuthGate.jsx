import LoginPage from "../LoginPage";
import TwoFactorSetupPage from "./TwoFactorSetupPage";
import { useAuth } from "../hooks/useAuth";

// Renders the app only for a logged-in user with two-step verification set
// up. Because the app mounts after that, its first requests already carry an
// access token that the backend accepts.
export default function AuthGate({ children }) {
  const { status, user } = useAuth();

  if (status === "loading") {
    return (
      <div className="auth-page">
        <div className="auth-loading">Loading…</div>
      </div>
    );
  }

  if (status !== "authenticated") {
    return <LoginPage />;
  }

  if (!user?.two_factor_enabled) {
    return <TwoFactorSetupPage />;
  }

  return children;
}
