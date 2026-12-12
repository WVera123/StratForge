import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import AuthProvider from "./components/AuthProvider";
import AuthGate from "./components/AuthGate";
import CookieNotice from "./components/CookieNotice";
import ErrorBoundary from "./components/ErrorBoundary";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <AuthGate>
          <ErrorBoundary>
            <App />
          </ErrorBoundary>
        </AuthGate>
      </AuthProvider>
      <CookieNotice />
    </BrowserRouter>
  </React.StrictMode>
);