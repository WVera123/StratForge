import InfoTip from "../InfoTip";
import { fmtDateTime, instrumentName } from "../sessions/sessionUtils";

// Comparison of a live session with its shadow session in Paper Trading
// (research 6.6.2, AT-14). Both run the same strategy at the same candle
// close, so every difference comes from the execution. Descriptive only:
// with tens of orders this is a measurement, not a test.

const TIPS = {
  price: "Live fill price against the shadow session's simulated price, in basis points (0.01%). Positive means the live order did worse: paid more on a buy, received less on a sell.",
  shortfall: "Implementation shortfall: the live fill price against the close of the signal candle, the price at which the strategy decided. The total effect of timing, spread and slippage.",
  slippage: "Live fill price against the best bid/ask when the order was sent. This is the slippage your settings should assume.",
  fee: "Live fee rate minus the fee rate used by the shadow session, in percentage points. A difference appears when your Kraken fee tier changes during the session.",
  volume: "Live executed quantity against the shadow's quantity: rounding, partial fills or too little balance.",
  latency: "Seconds from the candle close to sending the order, and from sending to the first fill.",
  missing: "Shadow orders without a live fill: refused by Kraken, refused by the Risk Manager, or skipped because the live session was paused or still had an open order.",
  equity: "Live equity minus shadow equity, as % of the starting capital. The total effect of all differences above.",
};

function isNumber(value) {
  return value !== null && value !== undefined && Number.isFinite(Number(value));
}

const bps = (value) => (isNumber(value) ? `${Number(value).toFixed(1)} bps` : "—");
const pct = (value, digits = 2) => (isNumber(value) ? `${Number(value).toFixed(digits)}%` : "—");
const secs = (value) => (isNumber(value) ? `${Number(value).toFixed(1)} s` : "—");
const num = (value) => (isNumber(value) ? Number(value).toLocaleString(undefined, { maximumFractionDigits: 8 }) : "—");
const worseClass = (value) => (isNumber(value) && Number(value) > 0 ? "sf-value--negative" : undefined);

function Distribution({ label, tip, stats, format }) {
  const hasValues = stats && stats.count > 0;
  return (
    <div className="metric-row">
      <span>
        {label} <InfoTip text={tip} floating />
      </span>
      <strong>
        {hasValues
          ? `median ${format(stats.median)} · p75 ${format(stats.p75)} · p90 ${format(stats.p90)} (n=${stats.count})`
          : "—"}
      </strong>
    </div>
  );
}

export default function ShadowComparison({ shadow, currencies = [], currency = "USD" }) {
  if (!shadow) return null;

  const { summary, equity_difference: equity, orders = [] } = shadow;
  const missing = summary.missing_orders;
  const money = (value) =>
    isNumber(value)
      ? new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(Number(value))
      : "—";

  return (
    <section className="sf-card ts-module">
      <div className="session-section__heading">
        <div>
          <h2>Comparison with Paper Trading</h2>
          <p>
            Shadow session #{shadow.session.id} runs the same strategy with the same settings in Paper Trading.
            Differences come only from the real execution.
          </p>
        </div>
        <span className="sf-count">{summary.matched_orders}</span>
      </div>

      {shadow.slippage_advice && (
        <div className="lt-banner lt-banner--info" role="status">
          <div>
            <strong>Slippage is higher than your setting</strong>
            <span>{shadow.slippage_advice.message}</span>
          </div>
        </div>
      )}

      <div className="metrics-list metrics-list-2col lt-shadow-metrics">
        <div className="metric-row">
          <span>
            Equity difference <InfoTip text={TIPS.equity} floating />
          </span>
          <strong className={isNumber(equity?.current_pct) && equity.current_pct < 0 ? "sf-value--negative" : undefined}>
            {pct(equity?.current_pct)} (live {money(equity?.live_equity)}, shadow {money(equity?.shadow_equity)})
          </strong>
        </div>
        <div className="metric-row">
          <span>
            Missing orders <InfoTip text={TIPS.missing} floating />
          </span>
          <strong>
            {missing.total} ({missing.not_executed} not executed, of which {missing.refused_by_risk_manager} by the
            Risk Manager; {missing.no_live_order} without a live order)
          </strong>
        </div>
        <Distribution label="Price deviation" tip={TIPS.price} stats={summary.price_deviation_bps} format={bps} />
        <Distribution label="Implementation shortfall" tip={TIPS.shortfall} stats={summary.implementation_shortfall_bps} format={bps} />
        <Distribution label="Slippage" tip={TIPS.slippage} stats={summary.slippage_bps} format={bps} />
        <Distribution label="Fee deviation" tip={TIPS.fee} stats={summary.fee_deviation_pct_points}
          format={(value) => (isNumber(value) ? `${Number(value).toFixed(3)} pp` : "—")} />
        <Distribution label="Volume deviation" tip={TIPS.volume} stats={summary.volume_deviation_pct} format={pct} />
        <Distribution label="Latency to send" tip={TIPS.latency} stats={summary.latency_to_send_s} format={secs} />
        <Distribution label="Latency to first fill" tip={TIPS.latency} stats={summary.latency_to_fill_s} format={secs} />
      </div>

      {orders.length > 0 && (
        <div className="sf-table-wrap">
          <table className="sf-table">
            <thead>
              <tr>
                <th>Candle</th>
                <th>Pair</th>
                <th>Side</th>
                <th>Status</th>
                <th>Live price</th>
                <th>Shadow price</th>
                <th>Price dev.</th>
                <th>Shortfall</th>
                <th>Slippage</th>
                <th>Fee live / shadow</th>
                <th>Volume dev.</th>
                <th>To send / fill</th>
              </tr>
            </thead>
            <tbody>
              {[...orders].reverse().map((row) => (
                <tr key={row.order_id}>
                  <td className="sf-table__primary">{fmtDateTime(row.candle_timestamp)}</td>
                  <td>{instrumentName(row.instrument_id, currencies)}</td>
                  <td>{row.side}</td>
                  <td>{row.shadow_order_id == null ? `${row.status} (no shadow order)` : row.status}</td>
                  <td>{num(row.live_price)}</td>
                  <td>{num(row.shadow_price)}</td>
                  <td className={worseClass(row.price_deviation_bps)}>{bps(row.price_deviation_bps)}</td>
                  <td className={worseClass(row.implementation_shortfall_bps)}>{bps(row.implementation_shortfall_bps)}</td>
                  <td className={worseClass(row.slippage_bps)}>{bps(row.slippage_bps)}</td>
                  <td>{pct(row.live_fee_rate_pct, 3)} / {pct(row.shadow_fee_rate_pct, 3)}</td>
                  <td>{pct(row.volume_deviation_pct)}</td>
                  <td>{secs(row.latency_to_send_s)} / {secs(row.latency_to_fill_s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
