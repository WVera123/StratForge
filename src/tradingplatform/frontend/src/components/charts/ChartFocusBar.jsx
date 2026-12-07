import "../../css/guidance.css";

// Bar above a price chart that says which trade/order is highlighted.
export default function ChartFocusBar({ focus, subject = "order", inRange = true, onClear }) {
  if (!focus) return null;

  return (
    <div className={`pt-focusbar${focus.tone ? ` pt-focusbar--${focus.tone}` : ""}`} role="status">
      <span>
        Showing the signal for {subject} <b>{focus.title}</b>
        {focus.detail ? ` · ${focus.detail}` : ""}
        {!inRange ? " (outside the loaded chart range)" : ""}
      </span>
      {onClear && (
        <button type="button" className="pt-focusbar__clear" onClick={onClear}>
          Clear
        </button>
      )}
    </div>
  );
}
