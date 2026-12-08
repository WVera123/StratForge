import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { AuthContext } from "../helpers/authContext";
import {
  account,
  completeMfaLogin,
  login as loginRequest,
  logout as logoutRequest,
  onSessionEnded,
  refreshSession,
  register as registerRequest,
} from "../helpers/auth";

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState("loading");
  const [notice, setNotice] = useState("");
  const statusRef = useRef(status);

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  useEffect(() => {
    let cancelled = false;

    // After a page reload the access token is gone; the refresh cookie gets a new one.
    refreshSession().then((session) => {
      if (cancelled) return;
      setUser(session?.user ?? null);
      setStatus(session ? "authenticated" : "anonymous");
    });

    const stopListening = onSessionEnded(() => {
      if (statusRef.current === "authenticated") {
        setNotice("Your session has ended. Please log in again.");
      }
      setUser(null);
      setStatus("anonymous");
    });

    return () => {
      cancelled = true;
      stopListening();
    };
  }, []);

  // Resolves to { mfaToken } when a 2FA code is still needed.
  const login = useCallback(async (email, password) => {
    const result = await loginRequest(email, password);

    if (result.mfaToken) {
      return result;
    }

    setNotice("");
    setUser(result.user);
    setStatus("authenticated");
    return {};
  }, []);

  const verifyCode = useCallback(async (mfaToken, code) => {
    const loggedIn = await completeMfaLogin(mfaToken, code);
    setNotice("");
    setUser(loggedIn);
    setStatus("authenticated");
  }, []);

  const reloadUser = useCallback(async () => {
    const current = await account.me();
    setUser(current);
    return current;
  }, []);

  const register = useCallback(async (name, email, password) => {
    const created = await registerRequest(name, email, password);
    setNotice("");
    setUser(created);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    setStatus("loading");
    await logoutRequest();
    setNotice("");
    setUser(null);
    setStatus("anonymous");
  }, []);

  const value = useMemo(
    () => ({ user, status, notice, login, verifyCode, register, logout, reloadUser }),
    [user, status, notice, login, verifyCode, register, logout, reloadUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
