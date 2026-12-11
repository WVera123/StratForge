import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import AccountSettings from "./components/AccountSettings";
import { DEFAULT_MAKER_FEE, DEFAULT_TAKER_FEE } from "./helpers/fees";

function SettingsPage({ settings, onSaveSettings }) {
  const [formData, setFormData] = useState({
    initialCapital: settings.initialCapital ?? 10000,
    takerFee: settings.takerFee ?? DEFAULT_TAKER_FEE,
    makerFee: settings.makerFee ?? DEFAULT_MAKER_FEE,
    slippage: settings.slippage ?? 0,
    positionSizing: settings.positionSizing ?? "fixed",
    positionAllocation: settings.positionAllocation ?? 100,
    spreadMode: settings.spreadMode ?? "observed",
    spread: settings.spread ?? 0
  });
  const [savedSuccess, setSavedSuccess] = useState(false);

  useEffect(() => {
    setFormData({
      initialCapital: settings.initialCapital ?? 10000,
      takerFee: settings.takerFee ?? DEFAULT_TAKER_FEE,
      makerFee: settings.makerFee ?? DEFAULT_MAKER_FEE,
      slippage: settings.slippage ?? 0,
      positionSizing: settings.positionSizing ?? "fixed",
      positionAllocation: settings.positionAllocation ?? 100,
      spreadMode: settings.spreadMode ?? "observed",
      spread: settings.spread ?? 0
    });
  }, [settings]);

  const handleChange = (event) => {
    const { name, value, type } = event.target;
    setFormData((previous) => ({
      ...previous,
      [name]: type === "number" ? (value === "" ? "" : Number(value)) : value
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    await onSaveSettings(formData);
    setSavedSuccess(true);
    window.setTimeout(() => setSavedSuccess(false), 3000);
  };

  const handleReset = async () => {
    const defaults = {
      initialCapital: 10000,
      takerFee: DEFAULT_TAKER_FEE,
      makerFee: DEFAULT_MAKER_FEE,
      slippage: 0,
      positionSizing: "fixed",
      positionAllocation: 100,
      spreadMode: "observed",
      spread: 0
    };
    setFormData(defaults);
    await onSaveSettings(defaults);
    setSavedSuccess(true);
    window.setTimeout(() => setSavedSuccess(false), 3000);
  };

  return (
    <div className="settings-page">
      <header className="settings-page-header">
        <h1>Platform Settings</h1>
        <p>Configure your global preferences and trading execution environment.</p>
      </header>

      <AccountSettings />

      <form onSubmit={handleSubmit}>
        <section className="settings-card">
          <div className="settings-card-header">
            <h2>Backtest Environment</h2>
          </div>
          <div className="settings-grid">
            <div className="form-group">
              <p className="settings-eyebrow">Execution Fees</p>
              <label htmlFor="makerFee">Exchange Maker Fee (%)</label>
              <input id="makerFee" name="makerFee" type="number" step="0.001" min="0" value={formData.makerFee} onChange={handleChange} required />

              <label htmlFor="takerFee" style={{ marginTop: '9px' }}>Exchange Taker Fee (%)</label>
              <input id="takerFee" name="takerFee" type="number" step="0.001" min="0" value={formData.takerFee} onChange={handleChange} required />
              <small>Signals are executed as market orders, so only the taker fee is charged. The defaults of 0.80% taker and 0.40% maker are Kraken's highest rates (30-day volume under $ 2,500); with more volume the fee is lower, e.g. 0.38% from $ 10,000. Your own rate is shown in your Kraken account under fees.</small>
            </div>
            <div className="form-group">
              <p className="settings-eyebrow">Slippage Control</p>
              <label htmlFor="slippage">Global Slippage Buffer (%)</label>
              <input id="slippage" name="slippage" type="number" step="0.001" min="0" value={formData.slippage} onChange={handleChange} required />
              <small>This buffer is automatically applied to every simulated order to account for order book depth and latency.</small>
            </div>
            <div className="form-group">
              <p className="settings-eyebrow">Bid/Ask Spread</p>
              <label htmlFor="spreadMode">Spread Source</label>
              <select id="spreadMode" name="spreadMode" value={formData.spreadMode} onChange={handleChange}>
                <option value="observed">Observed (live Kraken feed)</option>
                <option value="fixed">Fixed value</option>
              </select>
              {formData.spreadMode === "observed"
                ? <small>Observed: per instrument, the median spread recorded from the Kraken feed over the last 30 days. Realistic, and different per coin.</small>
                : <small>Fixed: the percentage below is used for every instrument. Predictable and reproducible, but ignores that some coins are more liquid than others.</small>}

              <label htmlFor="spread" style={{ marginTop: '9px' }}>
                {formData.spreadMode === "observed" ? "Fallback Spread (%)" : "Spread (%)"}
              </label>
              <input id="spread" name="spread" type="number" step="0.001" min="0" max="5" value={formData.spread} onChange={handleChange} required />
              {formData.spreadMode === "observed"
                ? <small>Fallback: used instead of the observed spread when less than 30 minutes of spread data has been recorded for an instrument (e.g. a new coin, or the feed hasn't run yet). With 0 such fills get no spread cost.</small>
                : <small>Full bid/ask spread as a percentage of the price, e.g. 0.02 = 0.02%. Buys pay half of it, sells pay the other half.</small>}
            </div>
            <div className="form-group">
              <p className="settings-eyebrow">How the spread is applied</p>
              <small>
                <strong>Backtests / strategy creation:</strong> historical candles have no bid/ask, so every fill uses the estimated spread from the setting on the left: buys half a spread above, sells half a spread below the candle price.
              </small>
              <small>
                <strong>Paper trading:</strong> orders fill at the live best ask (buy) or bid (sell), so this setting is normally not used. Only when no fresh quote (under 30 seconds old) is available does it fall back to the same estimate as backtests. A session keeps the settings it was started with.
              </small>
            </div>
          </div>
        </section>

        <section className="settings-card">
          <div className="settings-card-header">
            <h2>Capital &amp; Position Sizing</h2>
          </div>
          <div className="settings-grid">
            <div className="form-group">
              <label htmlFor="initialCapital">Starting Capital ($)</label>
              <input id="initialCapital" name="initialCapital" type="number" step="100" min="100" value={formData.initialCapital} onChange={handleChange} required />
              <small>Initial portfolio balance for backtesting and preview calculations.</small>
            </div>
            <div className="form-group">
              <label htmlFor="positionSizing">Default Sizing Method</label>
              <select id="positionSizing" name="positionSizing" value={formData.positionSizing} onChange={handleChange}>
                <option value="fixed">Fixed</option>
                <option value="compounding">Compounding</option>
              </select>
              {formData.positionSizing === "compounding" && <small>Compounding will automatically reinvest profits back into the strategy, potentially increasing returns over time.</small>}
              {formData.positionSizing === "fixed" && <small>Fixed sizing will allocate a consistent amount of capital per trade, regardless of portfolio growth.</small>}
              <small>Can also be changed for an individual backtest run.</small>
            </div>
            <div className="form-group">
              <label htmlFor="positionAllocation">Position Allocation (%)</label>
              <input id="positionAllocation" name="positionAllocation" type="number" step="1" min="0" max="100" value={formData.positionAllocation} placeholder="e.g. 100" onChange={handleChange} required />
              <small>Percentage of capital or equity allocated per trade.</small>
            </div>
          </div>
        </section>

        <section className="settings-security-card">
          <h2>API Access &amp; Security</h2>
          <p>
            Automated Trading uses an API key of your own Kraken account, without withdrawal rights. The key is
            encrypted on the server and only its last four characters are shown again.
          </p>
          <p>
            <Link to="/live-trading">Link or manage your Kraken key in Automated Trading →</Link>
          </p>
        </section>

        <div className="settings-actions">
          <button type="submit" className="button">Save Changes</button>
          <button type="button" className="button button-outline" onClick={handleReset}>Reset to Defaults</button>
          {savedSuccess && <span className="preview-status success-status">Settings saved successfully</span>}
        </div>
      </form>
    </div>
  );
}

export default SettingsPage;