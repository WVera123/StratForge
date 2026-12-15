import React, { useState } from "react";
import "./css/wiki.css";

const docSections = [
  { id: "getting_started", title: "Getting Started", description: "Learn the basics of the StratForge platform." },
  { id: "strategy_lifecycle", title: "Strategy Lifecycle", description: "Understand how to build, test, and deploy." },
  { id: "sample_splitting", title: "Sample Splitting", description: "Learn about in-sample and out-of-sample data." },
  { id: "costs_assumptions", title: "Costs & Assumptions", description: "Fees, slippage, spread and position sizing." },
  { id: "paper_trading", title: "Paper Trading", description: "Test a strategy on live market data with virtual money." },
  { id: "automated_trading", title: "Automated Trading", description: "Run a strategy with real orders on your own Kraken account." }
];

const principleSections = [
  { id: "mean_reversion", title: "Mean Reversion", description: "Trading around historical price averages." },
  { id: "trend_following", title: "Trend Following", description: "Capturing sustained directional movements." },
  { id: "pairs_trading", title: "Pairs Trading", description: "Trading temporary deviations between assets." },
  { id: "rule_based", title: "Rule-Based", description: "Building your own IF ... THEN rules." },
];

function WikiSection({ title, description, children }) {
  return (
    <section className="wiki-section">
      <div className="wiki-section-header">
        <h3>{title}</h3>
        {description && <p>{description}</p>}
      </div>
      <div className="wiki-section-content">{children}</div>
    </section>
  );
}

function WikiFeature({ title, description, children }) {
  return (
    <article className="wiki-feature">
      <h4>{title}</h4>
      {description && <p>{description}</p>}
      {children}
    </article>
  );
}

function WikiParameterList({ children }) {
  return <ul className="wiki-parameters">{children}</ul>;
}

function WikiPage() {
  const [activeSection, setActiveSection] = useState("getting_started");

  const allSections = [...docSections, ...principleSections];
  const activeSectionData = allSections.find(s => s.id === activeSection);

  return (
    <div className="wiki-page">
      <div className="wiki-header">
        <h1>Strategy Wiki</h1>
        <p>Learn how each trading principle works, how backtests, paper trading and automated trading fit together, and what the indicators, filters, and parameters do.</p>
      </div>

      <div className="wiki-layout">
        <aside className="sf-card wiki-sidebar">
          <div className="sf-label wiki-sidebar-header">
            <span>Documentation</span>
          </div>
          <nav className="wiki-nav">
            {docSections.map((section) => (
              <button
                key={section.id}
                className={`wiki-nav-item ${activeSection === section.id ? "active" : ""}`}
                onClick={() => setActiveSection(section.id)}
              >
                <span className="wiki-nav-title">{section.title}</span>
              </button>
            ))}
          </nav>

          <div className="sf-label wiki-sidebar-header wiki-sidebar-header-mt">
            <span>Core Principles</span>
          </div>
          <nav className="wiki-nav">
            {principleSections.map((section) => (
              <button
                key={section.id}
                className={`wiki-nav-item ${activeSection === section.id ? "active" : ""}`}
                onClick={() => setActiveSection(section.id)}
              >
                <span className="wiki-nav-title">{section.title}</span>
              </button>
            ))}
          </nav>
        </aside>

        <main className="sf-card wiki-content">
          <div className="wiki-content-header">
            <h2>{activeSectionData?.title}</h2>
            <p>{activeSectionData?.description}</p>
          </div>


          {activeSection === "getting_started" && (
            <>
              <div className="wiki-introduction">
                <p>
                  StratForge is a platform for creating trading strategies and evaluating
                  their performance against historical cryptocurrency market data.
                  Configure a trading principle, select your market conditions, and run
                  a backtest to see how your strategy would have performed.
                </p>
              </div>

              <WikiSection title="From Idea to Live Trading" description="StratForge has three stages. Each stage uses exactly the same strategy code.">
                <WikiParameterList>
                  <li><strong>1. Backtest</strong><span>Simulate the strategy on historical data in the Strategy workspace. Fast, and free of risk.</span></li>
                  <li><strong>2. Paper Trading</strong><span>Run the saved strategy on live Kraken market data with virtual money. No real orders are sent.</span></li>
                  <li><strong>3. Automated Trading</strong><span>Run the strategy with real orders on your own Kraken account, protected by limits and an emergency stop.</span></li>
                </WikiParameterList>
                <p className="wiki-note">
                  Move to the next stage only when the previous one gives results you trust.
                </p>
              </WikiSection>

              <WikiSection title="Your First Backtest" description="Follow these steps to run your first strategy simulation.">
                <WikiFeature title="1. Choose a Trading Principle">
                  <p>
                    Select one of the available principles: Mean Reversion, Trend Following,
                    Pairs Trading, or Rule-Based. Each principle provides a different approach to
                    identifying trading opportunities.
                  </p>
                </WikiFeature>

                <WikiFeature title="2. Configure Your Strategy">
                  <p>
                    Enable the indicators, filters, and exit conditions you want to use.
                    Adjust their parameters to define when the strategy should enter and
                    exit positions. Only enabled features are included in the strategy.
                  </p>
                </WikiFeature>

                <WikiFeature title="3. Configure the Backtest">
                  <WikiParameterList>
                    <li><strong>Asset</strong><span>Select the trading pair: BTC, ETH or SOL, priced in USD or EUR.</span></li>
                    <li><strong>Timeframe</strong><span>Choose the candle interval used by the strategy: 1m, 5m, 15m, 1h, 4h or 1d.</span></li>
                    <li><strong>Date Range</strong><span>Define the historical period to simulate.</span></li>
                    <li><strong>Starting Capital</strong><span>Set the initial capital used for the simulation.</span></li>
                    <li><strong>Position Sizing</strong><span>Choose fixed or compounding sizing and the share of capital per trade. Both are saved with the strategy.</span></li>
                  </WikiParameterList>
                  <p className="wiki-note">
                    Pairs Trading can only combine two pairs in the same currency, for example BTC/USD with ETH/USD.
                  </p>
                </WikiFeature>

                <WikiFeature title="4. Run and Review">
                  <p>
                    Start the backtest to simulate your strategy over the selected
                    historical data. Once completed, review the performance metrics,
                    equity curve, and individual trades to understand the results.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Understanding the Results" description="The backtest provides several ways to evaluate performance.">
                <WikiParameterList>
                  <li><strong>Performance Metrics</strong><span>Summarize profitability and risk, including returns, drawdown, win rate, and profit factor.</span></li>
                  <li><strong>Equity Curve</strong><span>Shows how the strategy's account value changes throughout the backtest.</span></li>
                  <li><strong>Trade Log</strong><span>Provides details of individual trades, including entries, exits, and trade outcomes.</span></li>
                </WikiParameterList>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Important</strong>
                <span>
                  A backtest evaluates a strategy using historical data. Positive
                  historical results do not guarantee future profitability.
                </span>
              </div>
            </>
          )}


          {activeSection === "strategy_lifecycle" && (
            <>
              <div className="wiki-introduction">
                <p>
                  Developing a trading strategy is an iterative process. A strategy
                  should be evaluated not only by its profitability, but also by its
                  consistency, risk exposure, and ability to perform under different
                  market conditions.
                </p>
              </div>

              <WikiSection title="The Development Cycle" description="A structured approach to developing and evaluating a trading strategy.">
                <WikiFeature title="1. Define the Strategy">
                  <p>
                    Start with a clear trading hypothesis. Decide what market behaviour
                    you want to capture and select the principle and indicators that
                    support that approach.
                  </p>
                </WikiFeature>

                <WikiFeature title="2. Configure and Inspect">
                  <p>
                    Enable the relevant features and adjust their parameters. Inspect
                    the strategy configuration to ensure that the selected conditions
                    represent the intended trading logic.
                  </p>
                </WikiFeature>

                <WikiFeature title="3. Evaluate Historical Performance">
                  <p>
                    Run a backtest using a defined asset, timeframe, date range, and
                    starting capital. Examine the results to identify strengths,
                    weaknesses, and periods of poor performance.
                  </p>
                </WikiFeature>

                <WikiFeature title="4. Refine the Strategy">
                  <p>
                    Use the results to identify potential improvements. Change parameters
                    or features deliberately, then run another backtest to determine
                    whether the change actually improves the strategy.
                  </p>
                </WikiFeature>

                <WikiFeature title="5. Validate the Results">
                  <p>
                    Evaluate the refined strategy on data that was not used during
                    development. This helps determine whether the observed performance
                    extends beyond the historical period used for experimentation.
                  </p>
                  <p className="wiki-note">
                    See Sample Splitting for an explanation of in-sample and
                    out-of-sample validation.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Evaluating a Strategy" description="Look beyond total return when deciding whether a strategy is effective.">
                <WikiFeature title="Profitability">
                  <p>
                    Total return and profit factor help assess how much the strategy
                    earns relative to its losses. A high return alone does not indicate
                    that a strategy is reliable.
                  </p>
                </WikiFeature>

                <WikiFeature title="Risk">
                  <p>
                    Maximum drawdown shows the largest decline from a previous equity
                    peak. It helps assess the losses and capital fluctuations a trader
                    would have experienced.
                  </p>
                </WikiFeature>

                <WikiFeature title="Consistency">
                  <p>
                    Examine the equity curve and trade log to understand when and how
                    the strategy generates its results. Check whether performance is
                    concentrated in a small number of trades or specific market periods.
                  </p>
                </WikiFeature>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Reproducibility</strong>
                <span>
                  When comparing backtests, keep track of the strategy configuration,
                  asset, timeframe, date range, and starting capital. Change one aspect
                  at a time where possible, so you can identify what caused a difference
                  in performance.
                </span>
              </div>
            </>
          )}


          {activeSection === "sample_splitting" && (
            <>
              <div className="wiki-introduction">
                <p>
                  Sample splitting separates historical market data into two distinct
                  periods: In-Sample data for strategy development and
                  Out-of-Sample data for validation. This helps identify
                  overfitting and provides a more realistic indication of how a
                  strategy may perform on previously unseen data.
                </p>
              </div>

              <WikiSection title="Why Split Historical Data?" description="Understanding overfitting and the purpose of validation.">
                <WikiFeature title="The Problem: Overfitting">
                  <p>
                    Overfitting occurs when a strategy is too closely tailored to a
                    particular historical dataset. Its parameters may produce excellent
                    backtest results because they capture historical noise rather than
                    repeatable market behaviour.
                  </p>
                </WikiFeature>

                <WikiFeature title="The Solution: Unseen Data">
                  <p>
                    By reserving part of the historical data for testing, you can
                    evaluate the strategy on a period that was not used to select
                    its indicators or optimize its parameters.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="How the Split Works" description="Historical data should be divided chronologically, not randomly.">
                <div className="wiki-example">
                  <div className="wiki-split-labels">
                    <span>Historical Data</span>
                    <span>Example: 70% / 30%</span>
                  </div>
                  <div className="wiki-split-bar">
                    <div className="wiki-split-training">
                      <strong>In-Sample</strong>
                      <span>70%</span>
                    </div>
                    <div className="wiki-split-testing">
                      <strong>Out-of-Sample</strong>
                      <span>30%</span>
                    </div>
                  </div>
                  <p className="wiki-note">
                    Earlier observations are used for development; later observations
                    are reserved for validation.
                  </p>
                </div>

                <WikiFeature title="In-Sample">
                  <p>
                    The portion of historical data used to develop the strategy and
                    select its parameters. You can experiment with different indicators
                    and configurations during this phase.
                  </p>
                </WikiFeature>

                <WikiFeature title="Out-of-Sample">
                  <p>
                    The reserved portion of historical data used to evaluate the
                    selected strategy. Its results provide an indication of whether
                    the strategy can perform beyond the data used during development.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Choosing a Split Ratio" description="The appropriate ratio depends on the amount of available historical data and the purpose of the test.">
                <div className="sf-table-wrap wiki-table-wrapper">
                  <table className="sf-table wiki-table">
                    <thead>
                      <tr>
                        <th>In-Sample</th>
                        <th>Out-of-Sample</th>
                        <th>Consideration</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td>80%</td>
                        <td>20%</td>
                        <td>More data available for strategy development.</td>
                      </tr>
                      <tr>
                        <td>70%</td>
                        <td>30%</td>
                        <td>Balanced allocation between development and validation.</td>
                      </tr>
                      <tr>
                        <td>60%</td>
                        <td>40%</td>
                        <td>Larger validation period, with less data for development.</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="wiki-note">
                  These are illustrative ratios, not universal rules. The split should
                  leave enough data in both periods to produce meaningful results.
                </p>
              </WikiSection>

              <WikiSection title="Interpreting the Results" description="Compare the two periods to assess how well the strategy generalizes.">
                <WikiFeature title="Consistent Performance">
                  <p>
                    Similar performance across both periods can indicate that the
                    strategy is less dependent on the specific data used during
                    development.
                  </p>
                </WikiFeature>

                <WikiFeature title="Weaker Out-of-Sample Performance">
                  <p>
                    A significant decline in profitability or increase in drawdown
                    may indicate overfitting, changing market conditions, or a strategy
                    that is not robust.
                  </p>
                </WikiFeature>

                <WikiFeature title="Repeated Optimization">
                  <p>
                    Avoid repeatedly adjusting parameters based on out-of-sample
                    results. Once you use that data to make development decisions,
                    it is no longer a truly unseen validation period.
                  </p>
                </WikiFeature>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Important</strong>
                <span>
                  Out-of-sample performance is not a guarantee of future results.
                  It is a validation method, not proof that a strategy will remain
                  profitable in live markets.
                </span>
              </div>
            </>
          )}


          {activeSection === "costs_assumptions" && (
            <>
              <div className="wiki-introduction">
                <p>
                  Every trade costs money. A strategy that looks profitable before costs can lose
                  money after them, especially on short timeframes with many trades. StratForge
                  charges the same costs in backtests, Paper Trading and Automated Trading, so the
                  results of the three stages can be compared.
                </p>
              </div>

              <WikiSection title="Execution Assumptions" description="You set these values in Settings.">
                <WikiParameterList>
                  <li><strong>Taker Fee</strong><span>Exchange fee on every market order, as a percentage of the order value. All signals are filled as market orders, so this is the fee that is charged.</span></li>
                  <li><strong>Maker Fee</strong><span>Fee for limit orders. Stored for reference only, because StratForge does not place limit orders.</span></li>
                  <li><strong>Slippage</strong><span>Extra price paid on each fill, because the price can move while the order is executed.</span></li>
                  <li><strong>Spread</strong><span>The gap between the best buy and sell price. Observed uses Kraken's live quotes; fixed uses the percentage from Settings.</span></li>
                  <li><strong>Starting Capital</strong><span>The virtual balance a backtest or paper session starts with.</span></li>
                </WikiParameterList>
              </WikiSection>

              <WikiSection title="Position Sizing" description="How much capital goes into one trade.">
                <WikiFeature title="Fixed">
                  <p>Every trade uses the same amount, based on the starting capital. Profits are not reinvested.</p>
                </WikiFeature>
                <WikiFeature title="Compounding">
                  <p>Each trade is sized from the current balance, so profits and losses are reinvested.</p>
                </WikiFeature>
                <WikiFeature title="Allocation">
                  <p>The share of the available capital that goes into one position. 100% means the full balance is used for each trade.</p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Round-Trip Costs" description="A complete trade pays its costs twice.">
                <p>
                  A trade first buys and later sells, so it pays the taker fee and slippage on both
                  orders. A trade only makes money when the price moves further than these
                  round-trip costs. The cost breakdown of a backtest or session shows how much of
                  the result went to fees and slippage.
                </p>
              </WikiSection>

              <WikiSection title="Margin Fees for Shorts" description="Short positions borrow the asset, and borrowing costs money.">
                <p>
                  When a strategy goes short, Kraken charges an opening fee once and a rollover fee
                  every 4 hours while the short stays open. Both are a percentage of the value of
                  the short. StratForge charges these fees in backtests and paper sessions too.
                </p>
                <div className="sf-table-wrap wiki-table-wrapper">
                  <table className="sf-table wiki-table">
                    <thead>
                      <tr>
                        <th>Coin</th>
                        <th>Opening fee</th>
                        <th>Rollover fee (per 4 hours)</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr><td>BTC</td><td>0.02%</td><td>0.02%</td></tr>
                      <tr><td>ETH</td><td>0.04%</td><td>0.04%</td></tr>
                      <tr><td>SOL</td><td>0.04%</td><td>0.04%</td></tr>
                    </tbody>
                  </table>
                </div>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Tip</strong>
                <span>
                  Look at the slippage sensitivity table in your backtest results. If a small increase
                  in slippage turns a profit into a loss, the strategy has little margin for real
                  trading costs.
                </span>
              </div>
            </>
          )}


          {activeSection === "paper_trading" && (
            <>
              <div className="wiki-introduction">
                <p>
                  Paper Trading runs a saved strategy on live Kraken market data with virtual
                  money. It shows how the strategy behaves on data that did not exist when you
                  built it, without risking real money. No real orders are sent.
                </p>
              </div>

              <WikiSection title="Starting a Session" description="Click New session + on the Paper Trading page.">
                <WikiFeature title="1. Choose a Strategy">
                  <p>
                    Pick any saved strategy from your workspace. The session uses exactly the same
                    strategy code as your backtest, with the strategy's pair and timeframe.
                  </p>
                </WikiFeature>
                <WikiFeature title="2. Check the Assumptions">
                  <p>
                    The fee, slippage, spread, starting capital and position sizing from Settings
                    are copied into the session when it starts. Later changes in Settings do not
                    affect a running session.
                  </p>
                </WikiFeature>
                <WikiFeature title="3. Review and Start">
                  <p>
                    The wizard shows when the first evaluation takes place: at the close of the
                    next candle of the strategy's timeframe.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="How a Session Runs" description="The server follows the market for you, also when your browser is closed.">
                <p>
                  Every time a candle closes, the strategy is evaluated. On a signal, a virtual
                  market order is filled at the ask (buy) or bid (sell), plus slippage and the
                  taker fee. A 1d strategy is therefore evaluated once a day, a 1m strategy every
                  minute.
                </p>
              </WikiSection>

              <WikiSection title="Managing Sessions" description="What each action does.">
                <WikiParameterList>
                  <li><strong>Pause</strong><span>No new trades are placed. Open positions stay open and their value keeps updating.</span></li>
                  <li><strong>Resume</strong><span>The strategy continues at the next candle close.</span></li>
                  <li><strong>Stop</strong><span>Ends the session. Open positions are closed at the bid/ask and the result is frozen.</span></li>
                  <li><strong>Run Again</strong><span>Starts a new session with the same strategy and the same saved assumptions.</span></li>
                  <li><strong>Go Live</strong><span>Opens the Automated Trading wizard with this paper session as its evidence.</span></li>
                </WikiParameterList>
              </WikiSection>

              <WikiSection title="Reading the Results" description="The portfolio overview combines all your sessions; the session details show one session.">
                <WikiParameterList>
                  <li><strong>Equity</strong><span>Cash plus the current value of open positions.</span></li>
                  <li><strong>Available Cash</strong><span>Virtual cash that is not tied up in an open position.</span></li>
                  <li><strong>Realised</strong><span>Profit or loss of closed trades, after fees.</span></li>
                  <li><strong>Unrealised</strong><span>Profit or loss of positions that are still open, valued at the latest price.</span></li>
                </WikiParameterList>
                <p className="wiki-note">
                  When you have both USD and EUR sessions, the portfolio shows a separate total per currency.
                </p>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Before going live</strong>
                <span>
                  Let a paper session run for at least 14 days and 30 completed trades. That gives
                  a better view of how the strategy behaves in different market conditions.
                </span>
              </div>
            </>
          )}


          {activeSection === "automated_trading" && (
            <>
              <div className="wiki-introduction">
                <p>
                  Automated Trading runs your strategy with <strong>real money</strong> on your
                  own Kraken account. StratForge places the orders for you; your money stays on
                  Kraken. Pages and buttons for real money are shown in red, so you cannot
                  mistake them for Paper Trading.
                </p>
              </div>

              <WikiSection title="1. Link Your Kraken Account" description="StratForge uses an API key that you create on Kraken.">
                <p>Create a key in Kraken under Settings › API with these rights:</p>
                <WikiParameterList>
                  <li><strong>Query</strong><span>Query Funds, Query Open Orders & Trades, Query Closed Orders & Trades.</span></li>
                  <li><strong>Orders</strong><span>Create & Modify Orders, Cancel & Close Orders.</span></li>
                  <li><strong>WebSockets</strong><span>Access WebSockets API.</span></li>
                </WikiParameterList>
                <p>
                  Never give the key the right to withdraw funds: StratForge refuses such a key.
                  Paste the key and secret on the Automated Trading page and confirm with your 2FA
                  code. The secret is stored encrypted and is never shown again.
                </p>
              </WikiSection>

              <WikiSection title="2. Start a Live Session" description="Use Go live in Paper Trading, or New live session + on the Automated Trading page.">
                <WikiFeature title="Strategy and Amount">
                  <p>
                    Choose the strategy and the amount the session may use. The money must already
                    be on your Kraken account, in the pair's currency (USD for BTC/USD, EUR for
                    BTC/EUR). StratForge cannot deposit or move money.
                  </p>
                </WikiFeature>
                <WikiFeature title="Costs and Limits">
                  <p>
                    The wizard shows your Kraken fee tier, the round-trip costs and the limits
                    that are checked before every order. You can change the limits.
                  </p>
                </WikiFeature>
                <WikiFeature title="Checklist and Confirmation">
                  <p>
                    The wizard compares your paper results with the checklist below. An item that
                    is not met does not block you, but you must confirm it explicitly. You then
                    confirm that you trade with real money, and start with your 2FA code.
                  </p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="The Checklist" description="Based on the paper session of the strategy.">
                <WikiParameterList>
                  <li><strong>30 Trades</strong><span>Enough completed trades show that orders, fills and costs work end to end.</span></li>
                  <li><strong>14 Days</strong><span>A longer run covers more market conditions.</span></li>
                  <li><strong>Net Profit</strong><span>The paper result after fees and slippage is positive.</span></li>
                  <li><strong>Drawdown</strong><span>The paper drawdown is at most 1.5 times the drawdown of the latest backtest.</span></li>
                </WikiParameterList>
              </WikiSection>

              <WikiSection title="Limits" description="Checked before every order. When a limit is hit, the order is not sent and the session pauses.">
                <div className="sf-table-wrap wiki-table-wrapper">
                  <table className="sf-table wiki-table">
                    <thead>
                      <tr>
                        <th>Limit</th>
                        <th>Default</th>
                        <th>What it does</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr><td>Daily loss</td><td>5%</td><td>Pauses when the session has lost this share of its amount since the start of the day (UTC). The position is kept.</td></tr>
                      <tr><td>Total loss</td><td>15%</td><td>Pauses when the session has lost this share since it started. The position is kept.</td></tr>
                      <tr><td>Largest order</td><td>Amount × allocation</td><td>A larger order points to a calculation error.</td></tr>
                      <tr><td>Orders per hour / day</td><td>3× the busiest paper hour / day</td><td>Stops a strategy that trades far more often than expected.</td></tr>
                      <tr><td>Price check</td><td>2%</td><td>Refuses the order when the Kraken price differs too much from the price the strategy decided on.</td></tr>
                      <tr><td>Spread check</td><td>0.5%</td><td>Refuses the order when the market is too thin.</td></tr>
                    </tbody>
                  </table>
                </div>
              </WikiSection>

              <WikiSection title="Short Positions" description="Strategies that can go short use Kraken spot margin.">
                <p>
                  A short is opened with leverage 2, but it is never larger than the session
                  amount. Margin costs an opening fee and a rollover fee every 4 hours (see Costs
                  & Assumptions). Margin trading is not regulated in the same way as spot trading,
                  so you confirm it separately when you start the session. Kraken issues a margin
                  call when the price rises about 60% above the short's entry, and liquidates the
                  short at about 80%. Rule-Based strategies only trade long and do not use margin.
                </p>
              </WikiSection>

              <WikiSection title="Managing a Live Session" description="The same views as Paper Trading, with real orders.">
                <WikiParameterList>
                  <li><strong>Pause</strong><span>No new orders. Open positions stay open.</span></li>
                  <li><strong>Resume</strong><span>Continues at the next candle close. Asks for your 2FA code.</span></li>
                  <li><strong>Stop</strong><span>Closes the position (sells a long, buys back a short) and ends the session.</span></li>
                  <li><strong>Notifications</strong><span>The bell in the top bar shows pauses, refused orders and other events. Items that need action are highlighted.</span></li>
                </WikiParameterList>
                <p className="wiki-note">
                  Only one live session can trade a pair at a time. The session pauses by itself
                  when something is wrong, for example when a limit is hit or there are too few
                  funds on Kraken.
                </p>
              </WikiSection>

              <WikiSection title="Comparison with Paper Trading" description="Every live session runs a hidden paper copy next to it.">
                <p>
                  The session details compare each live order with the same order in the paper
                  copy: the price difference, slippage, fees and delay. If the real slippage is
                  higher than your setting, StratForge advises you to raise it, so your backtests
                  become more realistic.
                </p>
              </WikiSection>

              <WikiSection title="Emergency Stop" description="Stops all live sessions at once. Does not ask for a 2FA code.">
                <WikiFeature title="Level 1 · Stop">
                  <p>No new orders, and open orders are canceled. Positions stay open.</p>
                </WikiFeature>
                <WikiFeature title="Level 2 · Stop and Close">
                  <p>No new orders, open orders are canceled, and the positions of all live sessions are closed.</p>
                </WikiFeature>
                <p>
                  Clearing the emergency stop asks for your 2FA code. The sessions are then paused,
                  and you resume them one by one.
                </p>
              </WikiSection>

              <div className="wiki-callout">
                <strong>When StratForge cannot reach Kraken</strong>
                <span>
                  If the page reports that the live trading worker is not running, act on Kraken
                  yourself: cancel open orders, and sell positions if needed. As a last resort,
                  revoke the API key on Kraken; that always stops StratForge.
                </span>
              </div>

              <div className="wiki-callout">
                <strong>Important</strong>
                <span>
                  Only trade with money you can afford to lose. Good backtest and paper results do
                  not guarantee future profits, and real fills can be worse than simulated ones.
                </span>
              </div>
            </>
          )}


          {activeSection === "mean_reversion" && (
            <>
              <div className="wiki-introduction">
                <p><strong>Mean Reversion</strong> strategies operate on the assumption that an asset's price tends to return toward its historical average over time. These strategies attempt to capitalize on unusually large deviations by buying when an asset appears relatively cheap and selling when it appears relatively expensive.</p>
              </div>

              <WikiSection title="Entry Signals" description="Indicators used to identify potential deviations from the mean.">
                <div className="wiki-callout">
                  <strong>Multiple entry signals</strong>
                  <span>When multiple entry signals are enabled, the strategy can enter when any valid entry condition is triggered.</span>
                </div>

                <WikiFeature title="Bollinger Bands" description="Generates signals when price moves outside a statistical volatility band, anticipating a possible move back toward the centerline.">
                  <WikiParameterList>
                    <li><strong>Bollinger Period</strong><span>The lookback period used to calculate the Simple Moving Average centerline.</span></li>
                    <li><strong>Bollinger Multiplier</strong><span>The number of standard deviations used to construct the upper and lower bands.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="RSI (Relative Strength Index)" description="A momentum oscillator measuring the speed and magnitude of recent price movements on a scale from 0 to 100.">
                  <WikiParameterList>
                    <li><strong>RSI Period</strong><span>The lookback period used to calculate average gains and losses.</span></li>
                    <li><strong>RSI Oversold</strong><span>The lower threshold below which the asset is considered oversold (Long entry condition).</span></li>
                    <li><strong>RSI Overbought</strong><span>The upper threshold above which the asset is considered overbought (Short entry condition).</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Z-Score" description="Measures how many standard deviations the current price is from its historical mean.">
                  <WikiParameterList>
                    <li><strong>Z-Score Period</strong><span>The rolling window used to calculate the mean and standard deviation.</span></li>
                    <li><strong>Z-Score Long Entry</strong><span>The negative threshold that triggers a long signal when price is unusually low.</span></li>
                    <li><strong>Z-Score Short Entry</strong><span>The positive threshold that triggers a short signal when price is unusually high.</span></li>
                    <li><strong>Z-Score Exit</strong><span>The target Z-Score used to close the position as price returns toward the mean.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="VWAP" description="Uses Volume Weighted Average Price as a reference level. Large deviations from VWAP can indicate a potential reversion opportunity.">
                  <p className="wiki-note">VWAP does not require additional parameters and is anchored automatically based on the selected timeframe (e.g. Daily reset).</p>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Filters & Exits" description="Additional controls that restrict entries or close positions.">
                <WikiFeature title="Trend Filter" description="Prevents mean-reversion trades from being taken against a strong broader trend.">
                  <WikiParameterList>
                    <li><strong>Trend Filter Period</strong><span>The lookback period used to calculate the macro moving average.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Time Stop" description="Limits the amount of time a position can remain open to prevent capital lockup in stale trades.">
                  <WikiParameterList>
                    <li><strong>Time Stop Periods</strong><span>The maximum number of candles a position can remain open before being closed automatically.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>
            </>
          )}

          {activeSection === "trend_following" && (
            <>
              <div className="wiki-introduction">
                <p><strong>Trend Following</strong> strategies attempt to capture large, sustained directional price movements. Instead of predicting market tops and bottoms, these strategies wait for evidence that a trend has formed and attempt to remain in the position while that trend continues.</p>
              </div>

              <WikiSection title="Entry Signals" description="Breakouts and moving-average systems used to identify emerging trends.">
                <div className="wiki-callout">
                  <strong>Multiple entry signals</strong>
                  <span>When multiple entry signals are enabled, the strategy can enter when any valid entry condition is triggered.</span>
                </div>

                <WikiFeature title="Dual Moving Average" description="Enters when a faster moving average crosses a slower moving average, signaling a shift in momentum.">
                  <WikiParameterList>
                    <li><strong>Short MA Period</strong><span>The fast-reacting lookback window.</span></li>
                    <li><strong>Long MA Period</strong><span>The slower benchmark moving average.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Moving Average Exit" description="Uses a moving average as an independent exit condition to lock in profits when a trend bends.">
                  <WikiParameterList>
                    <li><strong>MA Exit Period</strong><span>Closes a position when price crosses back through this selected moving average.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Triple Moving Average" description="Requires three moving averages to align in the same directional order before confirming a trend (Fast > Medium > Slow for Longs).">
                  <WikiParameterList>
                    <li><strong>Triple MA Fast / Medium / Slow</strong><span>The three respective lookback windows used to determine trend alignment.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Donchian Trend Breakout" description="Enters when price breaks the highest high or lowest low of the selected historical lookback period.">
                  <WikiParameterList>
                    <li><strong>Donchian Period</strong><span>The number of periods used to determine the highest high and lowest low breakout levels.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Bollinger Channel Breakout" description="Uses standard deviation rather than absolute price to determine volatility-adjusted breakout levels.">
                  <WikiParameterList>
                    <li><strong>Bollinger Period</strong><span>Lookback period for the centerline and standard deviation calculation.</span></li>
                    <li><strong>Bollinger Multiplier</strong><span>Number of standard deviations used to set the breakout boundary threshold.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="ATR Channel Breakout" description="Creates a volatility-adjusted channel around a moving average and uses channel breaks as directional signals.">
                  <WikiParameterList>
                    <li><strong>ATR Period</strong><span>The window used to calculate Average True Range.</span></li>
                    <li><strong>ATR MA Period</strong><span>The moving-average window used as the centerline.</span></li>
                    <li><strong>ATR Multiplier Upper / Lower</strong><span>Determines how far the upper and lower channel bands are placed from the centerline.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Confirmation Filters & Exits" description="Additional conditions used to confirm trends and manage positions.">
                <WikiFeature title="MACD Filter" description="Confirms that momentum agrees with the direction of the trend using the Moving Average Convergence Divergence indicator.">
                  <WikiParameterList>
                    <li><strong>MACD Fast / Slow / Signal</strong><span>The Exponential Moving Average periods used to calculate the MACD histogram and signal lines.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="ADX Filter" description="Measures trend strength and can filter out weak or sideways market conditions.">
                  <WikiParameterList>
                    <li><strong>ADX Period</strong><span>The lookback period for the Average Directional Index.</span></li>
                    <li><strong>ADX Threshold</strong><span>The minimum ADX value required for a directional trade to be allowed.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Macro Trend Filter" description="Restricts positions based on the direction of a longer-term moving average.">
                  <WikiParameterList>
                    <li><strong>Trend Filter Period</strong><span>The lookback period used for the macro moving average.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Time Exit / Stop" description="Closes an open position after a predefined number of candles.">
                  <WikiParameterList>
                    <li><strong>Time Stop Periods</strong><span>The maximum number of candles a position can remain open.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>
            </>
          )}

          {activeSection === "pairs_trading" && (
            <>
              <div className="wiki-introduction">
                <p><strong>Pairs Trading</strong>, also known as statistical arbitrage, involves trading two related assets when their historical price relationship temporarily deviates. The engine uses natural logarithm prices and Ordinary Least Squares (OLS) regression to calculate the Hedge Ratio and ensure scale-invariance across different cryptocurrencies.</p>
              </div>

              <WikiSection title="Spread & Signals" description="The core calculations used to identify deviations between the two assets.">
                <WikiFeature title="Spread Z-Score" description="Measures how far the current log-price spread is from its historical mean in standard-deviation units.">
                  <WikiParameterList>
                    <li><strong>Z-Score Period</strong><span>The rolling window used to calculate the spread mean and standard deviation.</span></li>
                    <li><strong>Z-Score Long Entry</strong><span>Negative threshold indicating that the spread has moved unusually low.</span></li>
                    <li><strong>Z-Score Short Entry</strong><span>Positive threshold indicating that the spread has moved unusually high.</span></li>
                    <li><strong>Z-Score Exit</strong><span>Target level used to close both legs as the spread normalizes (Target Reversion).</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Risk Management & Exits" description="Safeguards against structural divergence and capital lockup.">
                <WikiFeature title="Z-Score Stop Loss" description="Force-exits positions if the spread diverges beyond an extreme maximum threshold, protecting against broken correlations.">
                  <WikiParameterList>
                    <li><strong>Z-Score Stop Loss</strong><span>Absolute Z-Score limit. If the spread exceeds this threshold, the system logs a 'Stop Loss Hit' and exits.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Time Stop" description="Limits the amount of time a pairs position can remain open, freeing up margin if the pair fails to converge quickly.">
                  <WikiParameterList>
                    <li><strong>Time Stop Periods</strong><span>The maximum number of bars the strategy will hold the open legs before triggering a 'Time Limit Exit'.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Statistical Filters" description="Conditions used to determine whether the pair is historically suitable for mean-reversion trading.">
                <WikiFeature title="Correlation Filter" description="Checks whether the two assets generally move in the same direction before allowing an entry.">
                  <WikiParameterList>
                    <li><strong>Correlation Period</strong><span>Lookback window used to calculate the rolling Pearson correlation coefficient.</span></li>
                    <li><strong>Correlation Threshold</strong><span>Minimum correlation required before trades are allowed.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Cointegration Filter" description="Tests whether the long-term spread between the two assets is statistically stationary using the ADF test.">
                  <WikiParameterList>
                    <li><strong>Cointegration p-value Threshold</strong><span>Maximum p-value accepted from the Augmented Dickey-Fuller test (typically 0.05).</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>
            </>
          )}

          {activeSection === "rule_based" && (
            <>
              <div className="wiki-introduction">
                <p><strong>Rule-Based</strong> strategies let you write your own trading rules without code. You build each rule from blocks in the form <em>IF condition THEN action</em>. The rules are checked at every candle close, in the same way as the other principles.</p>
              </div>

              <WikiSection title="How Rules Are Checked" description="What happens at every candle close.">
                <WikiFeature title="Step by step">
                  <WikiParameterList>
                    <li><strong>1. A candle closes</strong><span>The rules are checked once per candle of the strategy's timeframe (for example once per hour on 1h). Prices inside the candle are not checked.</span></li>
                    <li><strong>2. Top to bottom</strong><span>Your rules are checked in the order you built them, starting with the first IF.</span></li>
                    <li><strong>3. First match wins</strong><span>The first rule whose condition is true gives its action for this candle. Rules below it are skipped for this candle.</span></li>
                    <li><strong>4. No match</strong><span>When no rule matches, nothing changes: an open position stays open and no position stays no position.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Actions set the position, they do not stack" description="An action says which position you want to have after this candle.">
                  <WikiParameterList>
                    <li><strong>long while already long</strong><span>Nothing happens. You do not buy a second time.</span></li>
                    <li><strong>exit while not in a position</strong><span>Nothing happens.</span></li>
                    <li><strong>Trade size</strong><span>How much is bought comes from the position sizing and allocation settings of the strategy, not from the rule.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Building Blocks" description="Click a block to add it to your rule. Use the delete button on a block to remove it again.">
                <WikiFeature title="Keywords">
                  <WikiParameterList>
                    <li><strong>IF</strong><span>Starts a new rule. Every rule begins with IF.</span></li>
                    <li><strong>THEN</strong><span>Separates the condition(s) from the action.</span></li>
                    <li><strong>AND</strong><span>Adds a condition that must be true as well. The rule only fires when the conditions on both sides of AND are true on the same candle.</span></li>
                    <li><strong>OR</strong><span>Adds an alternative condition. The rule fires when at least one side of OR is true.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Combining AND and OR" description="You can use as many ANDs and ORs in one rule as you like.">
                  <WikiParameterList>
                    <li><strong>AND goes before OR</strong><span>AND binds tighter than OR, as in arithmetic where × goes before +. "A AND B OR C" means "(A and B) or C": the rule fires when A and B are both true, or when C is true.</span></li>
                    <li><strong>No brackets</strong><span>Brackets are not available. To get "A AND (B OR C)", write "A AND B OR A AND C".</span></li>
                    <li><strong>Repeating "price"</strong><span>After AND or OR you may leave out "price": "price moves down 3 AND below 40000" works.</span></li>
                    <li><strong>No keyword</strong><span>Two conditions without AND or OR between them are treated as OR.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Variable" description="The value a condition looks at.">
                  <WikiParameterList>
                    <li><strong>price</strong><span>The closing price of the candle, in the quote currency of the pair (for BTCEUR that is euros). The highs and lows (wicks) of candles are not used: a wick down that closes higher does not count as a drop.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Conditions" description="Each condition has a value you can edit. Some also have a number of candles N.">
                  <WikiParameterList>
                    <li><strong>price moves up X%</strong><span>The close rose at least X% compared with the close of the previous candle. Only one candle is compared, so a slow rise over many candles does not count.</span></li>
                    <li><strong>price moves down X%</strong><span>The close fell at least X% compared with the close of the previous candle. Only one candle is compared, so a slow fall over many candles does not count.</span></li>
                    <li><strong>price drops from high X% over last N candles</strong><span>The close is at least X% below the highest close of the last N candles (the current candle included). Use this to catch a fall that is spread over several candles.</span></li>
                    <li><strong>price rises from low X% over last N candles</strong><span>The close is at least X% above the lowest close of the last N candles (the current candle included). Use this to catch a recovery that is spread over several candles.</span></li>
                    <li><strong>price above X</strong><span>The close is at or above the price X. X is a price, not a percentage.</span></li>
                    <li><strong>price below X</strong><span>The close is at or below the price X. X is a price, not a percentage.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Values X and N">
                  <WikiParameterList>
                    <li><strong>X (percentage)</strong><span>For moves up, moves down, drops from high and rises from low. 2.5 means 2.5%.</span></li>
                    <li><strong>X (price)</strong><span>For above and below. 40000 on BTCEUR means €40,000.</span></li>
                    <li><strong>N (candles)</strong><span>The number of candles to look back, at least 2. It counts candles of the strategy's timeframe: 20 candles is 20 hours on 1h and 20 days on 1d.</span></li>
                    <li><strong>History</strong><span>A condition with N only works once N candles of data are available. Backtests, paper and live trading load this history before they start, so the rule is ready on the first candle.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="Actions">
                  <WikiParameterList>
                    <li><strong>long</strong><span>Opens a long position (buys), if you are not in one yet.</span></li>
                    <li><strong>exit</strong><span>Closes the open position (sells), if you are in one.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="What Is Possible" description="An overview of what you can and cannot build.">
                <WikiFeature title="You can">
                  <WikiParameterList>
                    <li><strong>Several rules</strong><span>Start each rule with a new IF, for example one rule for entries and one for exits.</span></li>
                    <li><strong>Several conditions per rule</strong><span>Combine conditions with AND and OR, also different kinds, such as a percentage move AND a price level.</span></li>
                    <li><strong>Filters</strong><span>Use AND to only act in a certain situation, for example only buy a dip when the price is below a level.</span></li>
                    <li><strong>Take profit and stop loss</strong><span>Use exit rules with moves up / rises from low for profit, and moves down / drops from high or below for a loss limit.</span></li>
                    <li><strong>Price levels</strong><span>Buy or exit when the price crosses a fixed level with above and below.</span></li>
                  </WikiParameterList>
                </WikiFeature>

                <WikiFeature title="You cannot (yet)">
                  <WikiParameterList>
                    <li><strong>Brackets</strong><span>AND always goes before OR; you cannot change the order with brackets.</span></li>
                    <li><strong>Short positions</strong><span>Rule-Based strategies only go long.</span></li>
                    <li><strong>Percentage from entry price</strong><span>Moves are measured from earlier candles, not from the price you bought at.</span></li>
                    <li><strong>Indicators and volume</strong><span>Conditions only use the closing price. Use the other principles for indicators such as RSI or moving averages.</span></li>
                  </WikiParameterList>
                </WikiFeature>
              </WikiSection>

              <WikiSection title="Example: Dip Buying" description="Buy after a sharp drop in one candle, take profit or limit the loss.">
                <div className="wiki-example">
                  <p><strong>IF</strong> price moves up 2 <strong>OR</strong> price moves down 5 <strong>THEN</strong> exit</p>
                  <p><strong>IF</strong> price moves down 3 <strong>THEN</strong> long</p>
                </div>
                <p className="wiki-note">
                  The second rule buys after a drop of 3% in one candle. The first rule exits after a
                  rise of 2% or a further drop of 5% in one candle. The exit rule is placed first, so it
                  is not blocked by the long rule on the same candle.
                </p>
              </WikiSection>

              <WikiSection title="Example: Drop From a Recent High" description="Buy after a fall spread over several candles.">
                <div className="wiki-example">
                  <p><strong>IF</strong> price rises from low 2.5 over last 20 candles <strong>THEN</strong> exit</p>
                  <p><strong>IF</strong> price drops from high 2.5 over last 20 candles <strong>THEN</strong> long</p>
                </div>
                <p className="wiki-note">
                  On 1h candles the second rule buys once the close is 2.5% below the highest close of
                  the last 20 hours, even when no single candle fell 2.5%. The first rule exits once the
                  close is 2.5% above the lowest close of the last 20 hours.
                </p>
              </WikiSection>

              <WikiSection title="Example: Combining AND and OR" description="Only buy a dip at a low price, or buy a long fall.">
                <div className="wiki-example">
                  <p><strong>IF</strong> price rises from low 3 over last 20 candles <strong>OR</strong> price moves down 6 <strong>THEN</strong> exit</p>
                  <p><strong>IF</strong> price moves down 2 <strong>AND</strong> price below 40000 <strong>OR</strong> price drops from high 8 over last 50 candles <strong>THEN</strong> long</p>
                </div>
                <p className="wiki-note">
                  The long rule buys when one candle falls 2% while the close is below €40,000, or when
                  the close is 8% below the highest close of the last 50 candles. A 2% drop above
                  €40,000 is not enough on its own. The exit rule takes profit after a 3% recovery from
                  the recent low, or exits after a 6% drop in one candle.
                </p>
              </WikiSection>

              <WikiSection title="Example: Price Levels" description="Trade around fixed prices.">
                <div className="wiki-example">
                  <p><strong>IF</strong> price above 46000 <strong>OR</strong> below 38000 <strong>THEN</strong> exit</p>
                  <p><strong>IF</strong> price below 40000 <strong>THEN</strong> long</p>
                </div>
                <p className="wiki-note">
                  Buys when BTCEUR closes at or below €40,000. Exits at or above €46,000, or at or below
                  €38,000 to limit the loss. Note that "below 40000" stays true while the price is low: after
                  an exit at €38,000 the long rule buys again as soon as a candle closes between €38,000 and
                  €40,000.
                </p>
              </WikiSection>

              <WikiSection title="Tips" description="Avoid the most common surprises.">
                <WikiParameterList>
                  <li><strong>Put exit rules first</strong><span>The first matching rule wins. If the long rule is on top and still true, it hides your exit rule.</span></li>
                  <li><strong>Match X to the timeframe</strong><span>A 2.5% move in one candle is rare on 1m–1h candles. Use a smaller X, a larger timeframe, or drops from high / rises from low.</span></li>
                  <li><strong>Always add an exit</strong><span>Without an exit rule a position is never closed.</span></li>
                  <li><strong>Backtest first</strong><span>Check how often your rules fire in a backtest before you run them in paper or live trading.</span></li>
                </WikiParameterList>
              </WikiSection>

              <div className="wiki-callout">
                <strong>Long only</strong>
                <span>
                  Rule-Based strategies only open long positions. Exits are set by the exit
                  actions in your rules, so always add at least one exit rule.
                </span>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default WikiPage;