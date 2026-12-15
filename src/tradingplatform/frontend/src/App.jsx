
import { useEffect, useRef, useState } from "react";
import {
  Routes,
  Route,
  NavLink,
  Navigate,
  useNavigate,
  useLocation
} from "react-router-dom";

import "./css/App.css";
import "./css/stylesheet.css";
import "./css/home.css";

import HomePage from "./HomePage";
import StrategyPage from "./StrategyPage";
import SettingsPage from "./SettingsPage";
import WikiPage from "./WikiPage";
import PaperTradePage from "./PaperTradePage";
import LiveTradingPage from "./LiveTradingPage";
import NotificationBell from "./components/live/NotificationBell";
import ErrorBoundary from "./components/ErrorBoundary";
import AuthGate from "./components/AuthGate";
import TwoFactorSetupPage from "./components/TwoFactorSetupPage";
import LoginPage from "./LoginPage";
import { useAuth } from "./hooks/useAuth";
import { API_BASE_URL, apiFetch } from "./helpers/auth";
import { DEFAULT_MAKER_FEE, DEFAULT_TAKER_FEE } from "./helpers/fees";

const BASE_URL = API_BASE_URL;

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();
  const { status, user } = useAuth();
  const isAuthenticated = status === "authenticated";
  const previousStatus = useRef(status);

  const [currencies, setCurrencies] = useState([]);
  const [principles, setPrinciples] = useState([]);
  const [settings, setSettings] = useState({});
  const [error, setError] = useState("");

  const [builderMode, setBuilderMode] = useState(null);
  const [resetTrigger, setResetTrigger] = useState(0);

  const [strategies, setStrategies] = useState([]);
  const [strategiesLoading, setStrategiesLoading] = useState(true);
  const [strategiesError, setStrategiesError] = useState("");

  // The homepage is public, so account data is only loaded after login.
  useEffect(() => {
    if (!isAuthenticated) return;

    fetchCurrencies();
    fetchPrinciples();
    fetchSettings();
  }, [isAuthenticated]);

  // Refresh saved strategies whenever the homepage is opened.
  useEffect(() => {
    if (isAuthenticated && location.pathname === "/") {
      fetchStrategies();
    }
  }, [location.pathname, isAuthenticated]);

  // After logging in or registering, always start on the homepage.
  useEffect(() => {
    if (previousStatus.current === "anonymous" && status === "authenticated") {
      navigate("/", { replace: true });
    }

    previousStatus.current = status;
  }, [status, navigate]);


  async function fetchStrategies() {
    setStrategiesLoading(true);
    setStrategiesError("");

    try {
      const response = await apiFetch(`${BASE_URL}/strategies/get`);

      if (!response.ok) {
        throw new Error("Could not load saved strategies.");
      }

      const data = await response.json();

      const strategyList = Array.isArray(data)
        ? data
        : data?.items || data?.strategies || [];

      setStrategies(strategyList);
    } catch (err) {
      console.error("Error loading strategies:", err);

      setStrategiesError(
        err.message || "Could not load saved strategies."
      );

      setStrategies([]);
    } finally {
      setStrategiesLoading(false);
    }
  }

  async function fetchSettings() {
    try {
      const response = await apiFetch(`${BASE_URL}/settings`);

      if (!response.ok) {
        throw new Error("Could not load settings.");
      }

      const data = await response.json();

      setSettings({
        initialCapital:
          data.initialCapital !== undefined
            ? parseFloat(data.initialCapital)
            : 10000,

        takerFee:
          data.takerFee !== undefined
            ? parseFloat(data.takerFee)
            : DEFAULT_TAKER_FEE,

        makerFee:
          data.makerFee !== undefined
            ? parseFloat(data.makerFee)
            : DEFAULT_MAKER_FEE,

        slippage:
          data.slippage !== undefined
            ? parseFloat(data.slippage)
            : 0,

        positionSizing: data.positionSizing || "fixed"
      });
    } catch {
      setSettings({
        initialCapital: 10000,
        takerFee: DEFAULT_TAKER_FEE,
        makerFee: DEFAULT_MAKER_FEE,
        slippage: 0,
        positionSizing: "fixed"
      });
    }
  }

  const handleSaveSettings = async (newSettings) => {
    try {
      const response = await apiFetch(`${BASE_URL}/settings`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(newSettings)
      });

      if (!response.ok) {
        throw new Error("Failed to save settings.");
      }

      setSettings(newSettings);
    } catch (saveError) {
      console.error("Failed to save settings", saveError);
    }
  };

  async function fetchCurrencies() {
    try {
      const response = await apiFetch(`${BASE_URL}/currencies`);

      if (!response.ok) {
        throw new Error("Could not load currencies.");
      }

      setCurrencies(await response.json());
    } catch {
      setError("Could not load cryptocurrencies.");
    }
  }


  async function fetchPrinciples() {
    try {
      const response = await apiFetch(`${BASE_URL}/principles`);

      if (!response.ok) {
        throw new Error("Could not load principles.");
      }

      setPrinciples(await response.json());
    } catch {
      setError("Could not load strategy principles.");
    }
  }

  function handleCreateStrategy() {
    setBuilderMode("create");
    setResetTrigger((previous) => previous + 1);

    navigate("/workspace/create");
  }

  // Open the workspace with the selected strategy preloaded.
  // Homepage quick action: show the strategy selection screen
  function handleEditStrategy() {
    setBuilderMode("edit");
    navigate("/workspace/edit");
  }

  // Homepage quick action: also show the selection screen
  function handleBacktestStrategy() {
    setBuilderMode("edit");
    navigate("/workspace/edit");
  }

  // Individual strategy card: open that specific strategy
  function handleEditSpecificStrategy(strategyId) {
    setBuilderMode("edit");
    navigate(`/workspace/edit?strategy_id=${encodeURIComponent(strategyId)}`);
  }

  // Individual strategy card: open and backtest that specific strategy
  function handleBacktestSpecificStrategy(strategyId) {
    setBuilderMode("edit");
    navigate(
      `/workspace/edit?strategy_id=${encodeURIComponent(strategyId)}&run_backtest=true`
    );
  }

  function handleOpenWiki() {
    navigate("/wiki");
  }

  function handleOpenPaperTrading() {
    navigate("/paper-trading");
  }

  function handleOpenAutomatedTrading() {
    navigate("/live-trading");
  }

  function handleCloseWorkspace() {
    setBuilderMode(null);
    navigate("/");
  }

  const routeBuilderMode = location.pathname.endsWith("/edit")
    ? "edit"
    : "create";

  const isWorkspaceRoute = location.pathname.startsWith("/workspace");

  if (status === "loading") {
    return (
      <div className="auth-page">
        <div className="auth-loading">Loading…</div>
      </div>
    );
  }

  if (isAuthenticated && !user?.two_factor_enabled) {
    return <TwoFactorSetupPage />;
  }

  return (
    <div className="app">

      <header className={`app-header ${isAuthenticated ? "" : "app-header--guest"}`}>

        <div className="header-left">

          <button
            className="logo-button"
            aria-label="StratForge home"
            onClick={() => navigate("/")}
          >
            <span className="logo-mark">F</span>
            <span className="logo-word">STRATFORGE</span>
          </button>

          <nav
            className="main-navigation"
            aria-label="Main navigation"
          >
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                `main-navigation-item ${isActive ? "active" : ""}`
              }
            >
              Home
            </NavLink>

            <NavLink
              to="/workspace/create"
              className={() =>
                `main-navigation-item ${isWorkspaceRoute ? "active" : ""
                }`
              }
            >
              Strategy workspace
            </NavLink>

            <NavLink
              to="/paper-trading"
              className={({ isActive }) =>
                `main-navigation-item ${isActive ? "active" : ""}`
              }
            >
              Paper Trading
            </NavLink>

            <NavLink
              to="/live-trading"
              className={({ isActive }) =>
                `main-navigation-item ${isActive ? "active" : ""}`
              }
            >
              Automated Trading
            </NavLink>

            <NavLink
              to="/wiki"
              className={({ isActive }) =>
                `main-navigation-item ${isActive ? "active" : ""}`
              }
            >
              Wiki
            </NavLink>
          </nav>

        </div>

        <div className="header-right">

          {!isAuthenticated && (
            <button
              className="header-login-button"
              onClick={() => navigate("/login")}
            >
              Log in
            </button>
          )}

          {isAuthenticated && (
          <ErrorBoundary fallback={null}>
            <NotificationBell />
          </ErrorBoundary>
          )}

          {isAuthenticated && (
          <button
            className="user-profile-button"
            aria-label="Profile and settings"
            onClick={() => navigate("/settings")}
          >
            <span className="user-avatar">

              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                <circle cx="12" cy="7" r="4" />
              </svg>

            </span>
          </button>
          )}

        </div>

      </header>

      <main className="app-content">

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        <Routes>

          <Route
            path="/"
            element={
              <HomePage
                isGuest={!isAuthenticated}
                strategies={strategies}
                strategiesLoading={strategiesLoading}
                strategiesError={strategiesError}
                currencies={currencies}
                onCreateStrategy={handleCreateStrategy}
                onEditStrategy={handleEditSpecificStrategy}
                onEditExisting={handleEditStrategy}
                onBacktestStrategy={handleBacktestStrategy}
                onRunBacktest={handleBacktestSpecificStrategy}
                onOpenWiki={handleOpenWiki}
                onOpenPaperTrading={handleOpenPaperTrading}
                onOpenAutomatedTrading={handleOpenAutomatedTrading}
              />
            }
          />

          <Route
            path="/workspace/create"
            element={
              <AuthGate>
              <StrategyPage
                BASE_URL={BASE_URL}
                builderMode={routeBuilderMode}
                setBuilderMode={setBuilderMode}
                currencies={currencies}
                principles={principles}
                settings={settings}
                resetTrigger={resetTrigger}
                onClose={handleCloseWorkspace}
                onStrategiesChanged={fetchStrategies}
              />
              </AuthGate>
            }
          />

          <Route
            path="/workspace/edit"
            element={
              <AuthGate>
              <StrategyPage
                BASE_URL={BASE_URL}
                builderMode={routeBuilderMode}
                setBuilderMode={setBuilderMode}
                currencies={currencies}
                principles={principles}
                settings={settings}
                resetTrigger={resetTrigger}
                onClose={handleCloseWorkspace}
                onStrategiesChanged={fetchStrategies}
              />
              </AuthGate>
            }
          />

          <Route
            path="/paper-trading"
            element={
              <AuthGate>
              <PaperTradePage
                BASE_URL={BASE_URL}
                strategies={strategies}
                currencies={currencies}
              />
              </AuthGate>
            }
          />

          <Route
            path="/live-trading"
            element={<AuthGate><LiveTradingPage BASE_URL={BASE_URL} /></AuthGate>}
          />

          <Route
            path="/wiki"
            element={<AuthGate><WikiPage /></AuthGate>}
          />
          <Route
            path="/settings"
            element={
              <AuthGate>
              <SettingsPage
                settings={settings}
                onSaveSettings={handleSaveSettings}
              />
              </AuthGate>
            }
          />

          <Route
            path="/login"
            element={isAuthenticated ? <Navigate to="/" replace /> : <LoginPage />}
          />

          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />

        </Routes>

      </main>
    </div>
  );
}
