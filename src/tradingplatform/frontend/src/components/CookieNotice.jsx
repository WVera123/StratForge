import { useState } from "react";

import "../css/auth.css";

// StratForge uses one strictly necessary cookie (the httpOnly refresh token,
// sf_refresh). Telecommunicatiewet art. 11.7a requires informing the user, not
// consent, so this is a notice that does not block the app. Closing it is kept
// in localStorage so it is not shown on every visit.
const STORAGE_KEY = "sf_cookie_notice";
const NOTICE_VERSION = "1";

function isDismissed() {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === NOTICE_VERSION;
  } catch {
    return false;
  }
}

export default function CookieNotice() {
  const [dismissed, setDismissed] = useState(isDismissed);

  function dismiss() {
    try {
      window.localStorage.setItem(STORAGE_KEY, NOTICE_VERSION);
    } catch {
      // Storage blocked: hidden for this visit only.
    }
    setDismissed(true);
  }

  if (dismissed) {
    return null;
  }

  return (
    <div className="cookie-notice" role="status" aria-live="polite">
      <p>
        StratForge uses one functional cookie to keep you logged in. No tracking, analytics or advertising cookies.
      </p>
      <button type="button" className="sf-button sf-button--primary sf-button--small" onClick={dismiss}>
        OK
      </button>
    </div>
  );
}
