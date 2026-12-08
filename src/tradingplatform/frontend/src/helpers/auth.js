// Access token handling for the whole app.
//
// The access token lives only in this module's memory, never in localStorage
// (OWASP: local storage is readable by any script). The refresh token is an
// httpOnly cookie set by the backend and is only sent to /auth/*.

export const API_BASE_URL = "http://localhost:8001";

let accessToken = null;
let refreshPromise = null;
const sessionEndedListeners = new Set();

export function onSessionEnded(listener) {
  sessionEndedListeners.add(listener);
  return () => sessionEndedListeners.delete(listener);
}

function endSession() {
  accessToken = null;
  sessionEndedListeners.forEach((listener) => listener());
}

async function readError(response, fallback) {
  const body = await response.json().catch(() => ({}));

  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg).join(" ");
  }

  return body.detail || fallback;
}

async function postAuth(path, payload) {
  return fetch(`${API_BASE_URL}/auth/${path}`, {
    method: "POST",
    credentials: "include",
    headers: payload ? { "Content-Type": "application/json" } : undefined,
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

async function requestNewAccessToken() {
  // Two attempts: when another tab has just rotated the refresh token, the
  // first request still carries the old cookie and the second the new one.
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const response = await postAuth("refresh").catch(() => null);

    if (response?.ok) {
      const session = await response.json();
      accessToken = session.access_token;
      return session;
    }

    if (response && response.status !== 401) {
      break;
    }

    await new Promise((resolve) => setTimeout(resolve, 300));
  }

  accessToken = null;
  return null;
}

// Several components may ask at once (React StrictMode mounts twice); they
// share one request so the refresh token is rotated only once.
export function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = requestNewAccessToken().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

// Returns { mfaToken } when a code is needed first, or { user } for an account
// that has not set up two-factor authentication yet (it must do so next).
export async function login(email, password) {
  const response = await postAuth("login", { email, password });

  if (!response.ok) {
    throw new Error(await readError(response, "Could not log in."));
  }

  const result = await response.json();

  if (result.mfa_required) {
    return { mfaToken: result.mfa_token };
  }

  accessToken = result.access_token;
  return { user: result.user };
}

export async function completeMfaLogin(mfaToken, code) {
  const response = await postAuth("login/2fa", { mfa_token: mfaToken, code });

  if (!response.ok) {
    throw new Error(await readError(response, "Could not verify the code."));
  }

  const session = await response.json();
  accessToken = session.access_token;
  return session.user;
}

export async function register(name, email, password) {
  const response = await postAuth("register", { name, email, password });

  if (!response.ok) {
    throw new Error(await readError(response, "Could not create the account."));
  }

  const session = await response.json();
  accessToken = session.access_token;
  return session.user;
}

export async function logout() {
  await postAuth("logout").catch(() => null);
  endSession();
}

// Drop-in replacement for fetch() for calls to the StratForge API: adds the
// access token, and on a 401 refreshes it once and repeats the request.
export async function apiFetch(url, options = {}) {
  const isApiCall = String(url).startsWith(API_BASE_URL);

  if (!isApiCall) {
    return fetch(url, options);
  }

  const send = () =>
    fetch(url, {
      ...options,
      headers: {
        ...(options.headers || {}),
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
    });

  if (!accessToken) {
    await refreshSession();
  }

  let response = await send();

  if (response.status === 401) {
    const session = await refreshSession();

    if (!session) {
      endSession();
      return response;
    }

    response = await send();
  }

  return response;
}

// Account and two-factor calls. They also send the refresh cookie, which the
// backend uses to recognise the current login session.
async function accountRequest(path, { method = "POST", body } = {}) {
  const response = await apiFetch(`${API_BASE_URL}/auth/${path}`, {
    method,
    credentials: "include",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const error = new Error(await readError(response, "Something went wrong. Please try again."));
    error.status = response.status;
    throw error;
  }

  return response.status === 204 ? null : response.json();
}

export const account = {
  me: () => accountRequest("me", { method: "GET" }),

  changePassword: (currentPassword, newPassword, code) =>
    accountRequest("password", {
      body: { current_password: currentPassword, new_password: newPassword, code: code || null },
    }),

  startTwoFactorSetup: () => accountRequest("2fa/setup"),

  async enableTwoFactor(code) {
    const result = await accountRequest("2fa/enable", { body: { code } });
    accessToken = result.access_token;
    return result.recovery_codes;
  },

  async regenerateRecoveryCodes(code) {
    const result = await accountRequest("2fa/recovery-codes", { body: { code } });
    return result.recovery_codes;
  },

  // Step-up before a sensitive action (used by live trading later).
  async reauthenticate(code) {
    const session = await accountRequest("reauth", { body: { code } });
    accessToken = session.access_token;
    return session.user;
  },
};
