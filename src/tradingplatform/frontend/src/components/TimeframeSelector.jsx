import InfoTip from "./InfoTip";
import { STRATEGY_TIPS } from "./strategyTips";

function TimeframeSelector({
  value,
  onChange
}) {

  return (
    <div className="timeframe-section">
      <div className="form-group">

        <label htmlFor="timeframe">
          Candle Timeframe
          <InfoTip label="About the candle timeframe" text={STRATEGY_TIPS.timeframe} />
        </label>

        <select
          id="timeframe"
          value={value}
          onChange={(event) =>
            onChange(event.target.value)
          }
        >
          <option value="" disabled>
            Select timeframe
          </option>

          <option value="1m">
            1 minute
          </option>

          <option value="5m">
            5 minutes
          </option>

          <option value="15m">
            15 minutes
          </option>

          <option value="1h">
            1 hour
          </option>

          <option value="4h">
            4 hours
          </option>

          <option value="1d">
            1 day
          </option>

        </select>

      </div>
    </div>
  );
}


export default TimeframeSelector;