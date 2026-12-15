// Shown when orders were not placed because they were below the exchange
// minimum order (research document 6.2.3). The user closes it with the button.
export default function MinimumOrderWarning({ title, children, onDismiss }) {
  return (
    <div className="sf-alert sf-alert--warning" role="alert">
      <div className="sf-alert__body">
        <strong>{title}</strong>
        <div>{children}</div>
      </div>
      <button
        type="button"
        className="sf-alert__close"
        onClick={onDismiss}
        aria-label="Dismiss warning"
      >
        ×
      </button>
    </div>
  );
}
