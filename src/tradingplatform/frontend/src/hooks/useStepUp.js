import { useCallback, useRef, useState } from "react";

import { account } from "../helpers/auth";

// Step-up 2FA before an action with real money (AUTH-06). The backend answers
// 403 step_up_required when the last 2FA check is older than 10 minutes. The
// request is then repeated once after the user enters a code.
export default function useStepUp() {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [verifying, setVerifying] = useState(false);
  const pending = useRef(null);

  const withStepUp = useCallback(async (request) => {
    try {
      return await request();
    } catch (e) {
      if (e?.status !== 403 || e?.code !== "step_up_required") throw e;

      return new Promise((resolve, reject) => {
        pending.current = { request, resolve, reject };
        setError("");
        setOpen(true);
      });
    }
  }, []);

  const confirm = useCallback(async (code) => {
    if (!pending.current) return;

    setVerifying(true);
    setError("");

    try {
      await account.reauthenticate(code);
    } catch (e) {
      setError(e.message || "The code was not accepted.");
      setVerifying(false);
      return;
    }

    const { request, resolve, reject } = pending.current;
    pending.current = null;
    setOpen(false);
    setVerifying(false);

    try {
      resolve(await request());
    } catch (e) {
      reject(e);
    }
  }, []);

  const cancel = useCallback(() => {
    if (pending.current) {
      const cancelled = new Error("Cancelled.");
      cancelled.cancelled = true;
      pending.current.reject(cancelled);
      pending.current = null;
    }
    setOpen(false);
    setError("");
  }, []);

  return { withStepUp, stepUp: { open, error, verifying, confirm, cancel } };
}
