import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import "../../css/live-trading.css";
import { API_BASE_URL, apiFetch } from "../../helpers/auth";
import { fmtDateTime } from "../sessions/sessionUtils";

const POLL_MS = 30000;

// Notifications of Automated Trading in the app (6.5.6): automatic pauses,
// loss limits, the emergency stop, worker outages and key errors. The ones
// that need action are highlighted.
export default function NotificationBell() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const panel = useRef(null);

  const load = useCallback(async () => {
    try {
      const response = await apiFetch(`${API_BASE_URL}/live-trading/notifications`);
      if (!response.ok) return;
      const data = await response.json();
      // Anything but a list would break the header render; keep the last list.
      if (Array.isArray(data)) setItems(data);
    } catch {
      // Offline or not logged in: keep the last list.
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const id = setInterval(load, POLL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(id);
    };
  }, [load]);

  useEffect(() => {
    if (!open) return undefined;
    const close = (event) => {
      if (panel.current && !panel.current.contains(event.target)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const markRead = async (id) => {
    const path = id ? `/live-trading/notifications/${id}/read` : "/live-trading/notifications/read";
    await apiFetch(`${API_BASE_URL}${path}`, { method: "POST" }).catch(() => null);
    load();
  };

  const unread = items.filter((item) => !item.read_at);
  const urgent = unread.some((item) => item.action_required);

  return (
    <div className="lt-bell" ref={panel}>
      <button
        type="button"
        className={`lt-bell__button${urgent ? " is-urgent" : ""}`}
        aria-label={`Notifications, ${unread.length} unread`}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {unread.length > 0 && <span className="lt-bell__count">{unread.length}</span>}
      </button>

      {open && (
        <div className="lt-bell__panel" role="dialog" aria-label="Notifications">
          <div className="lt-bell__head">
            <strong>Notifications</strong>
            {unread.length > 0 && (
              <button type="button" className="ts-link" onClick={() => markRead(null)}>
                Mark all as read
              </button>
            )}
          </div>

          {items.length === 0 ? (
            <p className="lt-muted">No notifications. Automated Trading reports pauses, stops and outages here.</p>
          ) : (
            <ul className="lt-bell__list">
              {items.map((item) => (
                <li
                  key={item.id}
                  className={[
                    item.read_at ? "is-read" : "",
                    item.action_required ? "is-action" : "",
                  ].join(" ")}
                >
                  <div>
                    <strong>{item.title}</strong>
                    <p>{item.message}</p>
                    <time>{fmtDateTime(item.created_at)}</time>
                  </div>
                  {!item.read_at && (
                    <button type="button" className="ts-link" onClick={() => markRead(item.id)}>
                      Read
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}

          <button
            type="button"
            className="ts-link lt-bell__open"
            onClick={() => {
              setOpen(false);
              navigate("/live-trading");
            }}
          >
            Open Automated Trading →
          </button>
        </div>
      )}
    </div>
  );
}
