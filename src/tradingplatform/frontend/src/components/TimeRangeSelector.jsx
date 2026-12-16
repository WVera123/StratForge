import InfoTip from "./InfoTip";
import { STRATEGY_TIPS } from "./strategyTips";

function TimeRangeSelector({
  trainSplit,
  onSplitChange,
  datasetStartDate,
  onDatasetStartDateChange
}) {
  return (
    <div className="time-range-section">
      <div className="parameters-header">
        <h3>Data Range & Split</h3>

        <small>Configure dataset start and train/test split</small>
      </div>
      <div className="form-group">
        <label htmlFor="dataset-start-date">
          Dataset Start Date
          <InfoTip label="About the dataset start date" text={STRATEGY_TIPS.datasetStart} />
        </label>
        <input
          id="dataset-start-date"
          type="date"
          value={datasetStartDate}
          onChange={(event) => onDatasetStartDateChange(event.target.value)}
        />
        <small>Ignore data before this date to avoid low-volume periods.</small>

        <label htmlFor="train-split-slider" style={{ marginTop: "10px", marginBottom: "0px" }}>
          Training Split (In-Sample): {trainSplit}%
          <InfoTip label="About in-sample and out-of-sample" text={STRATEGY_TIPS.inSample} />
        </label>

        <input
          id="train-split-slider"
          className="train-split-slider"
          type="range"
          min="10"
          max="90"
          step="5"
          value={trainSplit}
          onChange={(event) => onSplitChange(Number(event.target.value))}
          style={{
            "--slider-progress": `${((trainSplit - 10) / 80) * 100}%`
          }}
        />

        <div className="data-split">
          <span>In-Sample: {trainSplit}%</span>
          <span>Out-of-Sample: {100 - trainSplit}%</span>
        </div>
        <small className="data-split-explanation">
          You tune the strategy on the in-sample part. The out-of-sample part is kept apart
          to check whether the strategy also works on data it has not seen before.
        </small>
      </div>
    </div>
  );
}

export default TimeRangeSelector;