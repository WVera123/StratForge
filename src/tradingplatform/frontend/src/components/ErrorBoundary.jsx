import { Component } from "react";

// Catches render errors below it, so one failing component shows a message
// instead of React unmounting the whole page (a white screen).
// Pass fallback={null} to hide the failing part silently.
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  // A new resetKey (e.g. a new backtest result) gives the children another try.
  componentDidUpdate(previousProps) {
    if (this.state.error && previousProps.resetKey !== this.props.resetKey) {
      this.setState({ error: null });
    }
  }

  componentDidCatch(error, info) {
    console.error("Render error caught by ErrorBoundary:", error, info?.componentStack);
  }

  render() {
    const { error } = this.state;
    const { children, fallback, title = "Something went wrong" } = this.props;

    if (!error) return children;
    if (fallback !== undefined) return fallback;

    return (
      <div className="sf-alert sf-alert--error" role="alert">
        <strong>{title}</strong>
        <p>{error.message || String(error)}</p>
        <button type="button" onClick={() => window.location.reload()}>
          Reload page
        </button>
      </div>
    );
  }
}
