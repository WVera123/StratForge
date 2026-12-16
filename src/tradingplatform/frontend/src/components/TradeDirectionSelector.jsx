import InfoTip from "./InfoTip";
import { STRATEGY_TIPS } from "./strategyTips";
import { DIRECTION_LABELS } from "./tradeDirection";

const DIRECTION_HINTS = {
  both: "Opens long positions on long signals and short positions on short signals.",
  long: "Only opens long positions. Short signals are not traded.",
  short: "Only opens short positions. Long signals are not traded.",
};

function TradeDirectionSelector({ value, onChange }) {
  const direction = value || "both";

  return (
    <div className="trade-direction-section">
      <div className="form-group">
        <label htmlFor="trade-direction">
          Trade Direction
          <InfoTip label="About the trade direction" text={STRATEGY_TIPS.tradeDirection} />
        </label>

        <select
          id="trade-direction"
          value={direction}
          onChange={(event) => onChange(event.target.value)}
        >
          {Object.entries(DIRECTION_LABELS).map(([key, label]) => (
            <option key={key} value={key}>{label}</option>
          ))}
        </select>

        <small>{DIRECTION_HINTS[direction]}</small>
      </div>
    </div>
  );
}

export default TradeDirectionSelector;
