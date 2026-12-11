import InfoTip from "./InfoTip";
import "../css/cost-breakdown.css";

// Result before and after costs, gross return per trade against the
// round-trip costs (break-even), costs per year and a warning when the gross
// return per trade is below 2x the round-trip costs (research 6.5.1, RISK-17).

const TIPS = {
  gross: "Result before fees, slippage and spread: the net result plus all trading costs.",
  margin: "A short is borrowed through Kraken spot margin. Kraken charges an opening fee and a rollover fee every 4 hours the short is open (BTC 0.02%, ETH and SOL 0.04% each, on the value of the short). They are booked when the short closes.",
  roundTrip: "Costs of one complete trade (buy and later sell): two fees, two times slippage and the full spread, relative to the trade value.",
  perYear: "Number of completed trades per year (extrapolated from this period) times the average costs per trade.",
  takerFee: "Market orders pay Kraken's taker fee. 0.80% is the highest rate (30-day volume under $ 2,500); with more volume the fee drops, e.g. 0.38% from $ 10,000. Your own rate is shown in your Kraken account under fees.",
};

function isNumber(value) {
  return value !== null && value !== undefined && Number.isFinite(Number(value));
}

export default function CostBreakdown({ summary, currency = "USD" }) {
  if (!summary) return null;

  const money = (value) =>
    isNumber(value)
      ? new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(Number(value))
      : "—";
  const pct = (value, digits = 2) => (isNumber(value) ? `${Number(value).toFixed(digits)}%` : "—");
  const signClass = (value) => (Number(value) > 0 ? "text-positive" : Number(value) < 0 ? "text-negative" : "");

  const gross = summary.avg_gross_per_trade_percentage;
  const cost = summary.round_trip_cost_percentage ?? summary.expected_round_trip_cost_percentage;
  const multiple = Number(summary.warning_multiple ?? 2);
  const threshold = isNumber(cost) ? Number(cost) * multiple : null;
  const hasTrades = Number(summary.round_trips) > 0 && isNumber(gross);

  const scaleMax = Math.max(Math.abs(Number(gross) || 0), Number(threshold) || 0, 0.01) * 1.15;
  const scaleMin = hasTrades && Number(gross) < 0 ? -scaleMax : 0;
  const position = (value) => ((Number(value) - scaleMin) / (scaleMax - scaleMin)) * 100;
  const zero = position(0);
  const barStyle = (value) => {
    const end = position(value);
    return { left: `${Math.min(zero, end)}%`, width: `${Math.abs(end - zero)}%` };
  };

  const isDefaultFee =
    isNumber(summary.taker_fee_percentage) &&
    Math.abs(Number(summary.taker_fee_percentage) - Number(summary.default_taker_fee_percentage)) < 1e-9;

  return (
    <div className="backtest-metrics-card cost-breakdown">
      <div className="exit-reasons-header">
        <h4>Costs</h4>
      </div>

      {summary.warning && (
        <div className="cost-breakdown__warning" role="alert">
          <span className="cost-breakdown__warning-icon" aria-hidden="true">!</span>
          <div>
            <strong>Costs eat most of the return</strong>
            <span>
              The gross return per trade ({pct(gross)}) is below {multiple}× the round-trip costs ({pct(cost)}).
              Live, small differences in fees or slippage can make this strategy lose money. Strategies with
              fewer trades and a larger move per trade are less sensitive to costs.
            </span>
          </div>
        </div>
      )}

      <div className="cost-breakdown__compare">
        <div>
          <span>Before costs <InfoTip text={TIPS.gross} /></span>
          <strong className={signClass(summary.gross_result)}>{money(summary.gross_result)}</strong>
          <small>{pct(summary.gross_return_percentage)}</small>
        </div>
        <div>
          <span>Trading costs</span>
          <strong>{money(summary.total_costs)}</strong>
          <small>
            fees {money(summary.fees)} · slippage {money(summary.slippage)} · spread {money(summary.spread)}
            {summary.margin_fees > 0 && (
              <>
                <br />
                of the fees {money(summary.margin_fees)} margin fees for shorts <InfoTip text={TIPS.margin} />
              </>
            )}
          </small>
        </div>
        <div>
          <span>After costs</span>
          <strong className={signClass(summary.net_result)}>{money(summary.net_result)}</strong>
          <small>{pct(summary.net_return_percentage)}</small>
        </div>
      </div>

      <div className="cost-breakdown__chart">
        <p className="cost-breakdown__chart-title">
          Gross return per trade vs. round-trip costs <InfoTip text={TIPS.roundTrip} />
        </p>
        {hasTrades ? (
          <div className="cost-breakdown__plot">
            <div className="cost-breakdown__row">
              <span className="cost-breakdown__label">Gross return per trade</span>
              <div className="cost-breakdown__track">
                <div
                  className={`cost-breakdown__bar cost-breakdown__bar--gross${Number(gross) < Number(threshold) ? " is-below" : ""}`}
                  style={barStyle(gross)}
                  title={`Gross return per trade: ${pct(gross, 3)} (${money(summary.avg_gross_per_trade)})`}
                />
              </div>
              <strong>{pct(gross)}</strong>
            </div>
            <div className="cost-breakdown__row">
              <span className="cost-breakdown__label">Round-trip costs</span>
              <div className="cost-breakdown__track">
                <div
                  className="cost-breakdown__bar cost-breakdown__bar--cost"
                  style={barStyle(cost)}
                  title={`Round-trip costs: ${pct(cost, 3)} (${money(summary.avg_cost_per_trade)})`}
                />
              </div>
              <strong>{pct(cost)}</strong>
            </div>
            <div className="cost-breakdown__row cost-breakdown__row--axis">
              <span />
              <div className="cost-breakdown__track cost-breakdown__track--axis">
                <i className="cost-breakdown__marker" style={{ left: `${position(cost)}%` }}>
                  <em>break-even</em>
                </i>
                <i className="cost-breakdown__marker cost-breakdown__marker--warn" style={{ left: `${position(threshold)}%` }}>
                  <em>{multiple}× costs</em>
                </i>
              </div>
              <span />
            </div>
          </div>
        ) : (
          <p className="cost-breakdown__empty">
            No completed trades yet. Expected round-trip costs with the current settings: {pct(summary.expected_round_trip_cost_percentage)}.
          </p>
        )}
      </div>

      <div className="metrics-list metrics-list-2col">
        <div className="metric-row">
          <span>Completed trades</span>
          <strong>{summary.round_trips ?? 0}</strong>
        </div>
        <div className="metric-row">
          <span>Avg. gross / cost / net per trade</span>
          <strong>
            {money(summary.avg_gross_per_trade)} / {money(summary.avg_cost_per_trade)} / {money(summary.avg_net_per_trade)}
          </strong>
        </div>
        <div className="metric-row">
          <span>Trades per year (est.)</span>
          <strong>{isNumber(summary.round_trips_per_year) ? Number(summary.round_trips_per_year).toFixed(1) : "—"}</strong>
        </div>
        <div className="metric-row">
          <span>Costs per year (est.) <InfoTip text={TIPS.perYear} /></span>
          <strong>
            {money(summary.costs_per_year)}
            {isNumber(summary.costs_per_year_percentage) ? ` (${pct(summary.costs_per_year_percentage, 1)} of capital)` : ""}
          </strong>
        </div>
        <div className="metric-row">
          <span>Taker fee used <InfoTip text={TIPS.takerFee} /></span>
          <strong>
            {pct(summary.taker_fee_percentage, 3)}
            {isDefaultFee ? " (highest Kraken rate)" : ""}
          </strong>
        </div>
        <div className="metric-row">
          <span>Warning below</span>
          <strong>{isNumber(threshold) ? `${pct(threshold)} per trade` : "—"}</strong>
        </div>
      </div>
    </div>
  );
}
