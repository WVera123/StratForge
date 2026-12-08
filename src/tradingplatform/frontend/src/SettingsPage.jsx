import { useEffect, useState } from "react";

import AccountSettings from "./components/AccountSettings";

function SettingsPage({ settings, onSaveSettings }) {
  const [formData, setFormData] = useState({
    initialCapital: settings.initialCapital ?? 10000,
    takerFee: settings.takerFee ?? 0,
    makerFee: settings.makerFee ?? 0,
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
      takerFee: settings.takerFee ?? 0,
      makerFee: settings.makerFee ?? 0,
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
      takerFee: 0,
      makerFee: 0,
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
            </div>
            <div className="form-group">
              <p className="settings-eyebrow">Slippage Control</p>
              <label htmlFor="slippage">Global Slippage Buffer (%)</label>
              <input id="slippage" name="slippage" type="number" step="0.001" min="0" value={formData.slippage} onChange={handleChange} required />
              <small>This buffer is automatically applied to every simulated order to account for order book depth and latency.</small>
            </div>
            <div className="form-group">
              <p className="settings-eyebrow">Bid/Ask Spread</p>
              <label htmlFor="spreadMode">Backtest Spread Source</label>
              <select id="spreadMode" name="spreadMode" value={formData.spreadMode} onChange={handleChange}>
                <option value="observed">Observed (live Kraken feed)</option>
                <option value="fixed">Fixed value</option>
              </select>

              <label htmlFor="spread" style={{ marginTop: '9px' }}>
                {formData.spreadMode === "observed" ? "Fallback Spread (%)" : "Spread (%)"}
              </label>
              <input id="spread" name="spread" type="number" step="0.001" min="0" max="5" value={formData.spread} onChange={handleChange} required />
            </div>
            <div className="form-group">
              <small>
                Historical candles have no bid/ask, so backtests buy half a spread above and sell half a spread below the candle price.
                {formData.spreadMode === "observed"
                  ? " Observed uses the median spread recorded from the live feed over the last 30 days; the fallback is used until at least 30 minutes have been recorded."
                  : " The fixed value is used for every instrument."}
                {" "}Paper trading uses the live bid/ask instead.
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
          <p>API keys are required for live data feeds and automated execution. Keys should be encrypted at rest and never transmitted in plain text.</p>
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