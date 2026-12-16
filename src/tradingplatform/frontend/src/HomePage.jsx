
import { useEffect, useRef, useState } from "react";
import { apiFetch } from "./helpers/auth";
import ScrollStory from "./components/ScrollStory";
import HeroMarketCard from "./components/HeroMarketCard";
import "./css/home.css";

function ArrowRightIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M5 12h14M13 5l7 7-7 7"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function BookIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22V5.5Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path
        d="M4 18.5A2.5 2.5 0 0 1 6.5 16H20"
        stroke="currentColor"
        strokeWidth="1.7"
      />
    </svg>
  );
}

// The paper-trading flow, in the colours used on the Paper Trading page.
const PAPER_STEPS = [
  { number: "01", tone: "indigo", title: "Choose a strategy", text: "Pick any saved strategy; the same code as your backtest runs." },
  { number: "02", tone: "teal", title: "Check assumptions", text: "Fees, slippage, spread and capital come from your Settings." },
  { number: "03", tone: "amber", title: "Start & monitor", text: "Evaluated at every candle close on live Kraken prices." },
  { number: "04", tone: "pink", title: "Manage the session", text: "Pause to stop trading for a while, stop to end it and keep the result, or run it again." }
];

// The automated-trading flow, as on the Automated Trading page.
const LIVE_STEPS = [
  { number: "01", tone: "indigo", title: "Link Kraken", text: "Add an API key without withdrawal rights. Your money stays on Kraken." },
  { number: "02", tone: "teal", title: "Go live", text: "From a paper session or straight from a saved strategy." },
  { number: "03", tone: "amber", title: "Confirm", text: "Check costs, limits and your paper results, then start with your 2FA code." },
  { number: "04", tone: "pink", title: "Monitor", text: "Sessions pause on problems; the emergency stop halts everything at once." }
];

const SHOWCASE_VIDEO = "/media/stratforge-workspace-journey-16x9.mp4";
const SHOWCASE_POSTER = "/media/stratforge-workspace-journey-poster.jpg";

function PlayIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z" />
    </svg>
  );
}

function PauseIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <rect x="6.5" y="5" width="4" height="14" rx="1.2" />
      <rect x="13.5" y="5" width="4" height="14" rx="1.2" />
    </svg>
  );
}

function SoundIcon({ muted }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 9.5h3.5L12 5.5v13l-4.5-4H4v-5Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      {muted ? (
        <path d="m16 9.5 5 5m0-5-5 5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      ) : (
        <path d="M16 9a4 4 0 0 1 0 6m2.5-8.5a7.5 7.5 0 0 1 0 11" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      )}
    </svg>
  );
}

// Full-width showcase film. Guests get it playing muted as soon as it scrolls
// into view; logged-in users start it themselves.
function ShowcaseVideo({ autoPlay, onStart }) {
  const videoRef = useRef(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(true);
  const [ended, setEnded] = useState(false);
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !autoPlay) return;

    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion || typeof IntersectionObserver === "undefined") return;

    let startedOnce = false;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && !startedOnce) {
          startedOnce = true;
          video.play().catch(() => {});
        } else if (!entry.isIntersecting && !video.paused) {
          video.pause();
        }
      },
      { threshold: 0.5 }
    );

    observer.observe(video);
    return () => observer.disconnect();
  }, [autoPlay]);

  function togglePlay() {
    const video = videoRef.current;
    if (!video) return;

    if (video.paused) {
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }

  function toggleMute() {
    const video = videoRef.current;
    if (!video) return;

    video.muted = !video.muted;
    setMuted(video.muted);
  }

  return (
    <section className="home-video" aria-labelledby="home-video-title">
      <div className="home-video-heading">
        <span className="sf-label home-video-eyebrow">See StratForge in action</span>
        <h2 id="home-video-title">
          From a trading idea to an automated strategy, in under a minute.
        </h2>
      </div>

      <div className="home-video-stage">
        <video
          ref={videoRef}
          className="home-video-player"
          src={SHOWCASE_VIDEO}
          poster={SHOWCASE_POSTER}
          muted
          playsInline
          preload="metadata"
          aria-label="StratForge showcase: build a strategy, preview signals, backtest, review results, paper trade and automate it on Kraken."
          onClick={togglePlay}
          onPlay={() => {
            setPlaying(true);
            setEnded(false);
          }}
          onPause={() => setPlaying(false)}
          onEnded={() => {
            setPlaying(false);
            setEnded(true);
          }}
          onTimeUpdate={(event) => {
            const { currentTime, duration } = event.currentTarget;
            setProgress(duration ? currentTime / duration : 0);
          }}
        />

        {!playing && (
          <button
            type="button"
            className="home-video-big-play"
            onClick={togglePlay}
            aria-label={ended ? "Replay video" : "Play video"}
          >
            <PlayIcon />
          </button>
        )}

      </div>

      <div className="home-video-controls">
        <button
          type="button"
          className="home-video-control"
          onClick={togglePlay}
          aria-label={playing ? "Pause video" : "Play video"}
        >
          {playing ? <PauseIcon /> : <PlayIcon />}
        </button>

        <span className="home-video-progress" aria-hidden="true">
          <span style={{ transform: `scaleX(${progress})` }} />
        </span>

        <button
          type="button"
          className="home-video-control"
          onClick={toggleMute}
          aria-label={muted ? "Turn sound on" : "Turn sound off"}
        >
          <SoundIcon muted={muted} />
        </button>
      </div>

      <div className="home-video-cta">
        <button
          type="button"
          className="sf-button sf-button--primary"
          onClick={onStart}
        >
          Start building your first strategy <ArrowRightIcon />
        </button>
      </div>
    </section>
  );
}

// The scroll story needs room for the 1920x1080 stage; smaller screens get the film.
const STORY_QUERY = "(min-width: 900px)";

function useWideScreen() {
  const [wide, setWide] = useState(() => window.matchMedia(STORY_QUERY).matches);

  useEffect(() => {
    const query = window.matchMedia(STORY_QUERY);
    const update = () => setWide(query.matches);
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);

  return wide;
}

function getStrategyTitle(strategy) {
  return strategy.title || strategy.name || `Strategy ${strategy.id}`;
}

function getCurrency(strategy) {
  return (
    strategy.symbol ||
    strategy.crypto_symbol ||
    strategy.pair ||
    strategy.currency ||
    (strategy.base_asset && strategy.quote_asset
      ? `${strategy.base_asset}/${strategy.quote_asset}`
      : null) ||
    "Not specified"
  );
}

function getEnabledFeatures(strategy) {
  const features =
    strategy.enabled_features ||
    strategy.enabledFeatures ||
    strategy.features ||
    strategy.parameters ||
    [];

  if (Array.isArray(features)) {
    return features
      .map((feature) => {
        if (typeof feature === "string") return feature;

        return (
          feature.label ||
          feature.title ||
          feature.name ||
          feature.key
        );
      })
      .filter(Boolean);
  }

  if (features && typeof features === "object") {
    return Object.entries(features)
      .filter(([, value]) => {
        if (typeof value === "boolean") return value;
        return value?.enabled === true;
      })
      .map(([key]) => key);
  }

  return [];
}

function getHistoricalWindow(strategy) {
  const start =
    strategy.start_date ||
    strategy.startDate ||
    strategy.historical_start ||
    strategy.dataset_start_date;

  const end =
    strategy.end_date ||
    strategy.endDate ||
    strategy.historical_end ||
    strategy.dataset_end_date;

  if (start && end) return `${start} – ${end}`;
  if (start) return `From ${start}`;
  if (end) return `Until ${end}`;

  return "Not specified";
}

function getCurrencyLabel(currency) {
  if (!currency) return null;

  if (typeof currency === "string") return currency;

  if (currency.symbol) return currency.symbol;

  if (currency.base_asset && currency.quote_asset) {
    return `${currency.base_asset}/${currency.quote_asset}`;
  }

  return currency.base_asset || currency.quote_asset || null;
}

function getStrategyCurrency(strategy, currencies = []) {
  const embeddedCurrency =
    strategy.currency ||
    strategy.instrument ||
    strategy.crypto;

  const embeddedLabel = getCurrencyLabel(embeddedCurrency);

  if (embeddedLabel) return embeddedLabel;

  const currencyMap = new Map(
    currencies.map((currency) => [
      String(currency.id),
      getCurrencyLabel(currency)
    ])
  );

  const crypto1Id = strategy.crypto1 ?? strategy.crypto1_id;
  const crypto2Id = strategy.crypto2 ?? strategy.crypto2_id;

  const crypto1 =
    crypto1Id != null ? currencyMap.get(String(crypto1Id)) : null;

  const crypto2 =
    crypto2Id != null ? currencyMap.get(String(crypto2Id)) : null;

  if (crypto1 && crypto2) return `${crypto1} / ${crypto2}`;
  if (crypto1) return crypto1;
  if (crypto2) return crypto2;

  return (
    strategy.symbol ||
    strategy.crypto_symbol ||
    strategy.pair ||
    strategy.currency_symbol ||
    "Not specified"
  );
}

function formatDate(value) {
  if (!value) return null;

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return String(value);
  }

  return date.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric"
  });
}

function EditIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 20h9"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
      <path
        d="m16.5 3.5 4 4L8 20l-5 1 1-5L16.5 3.5Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function BacktestIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M3 19V5M3 19h18"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="m6 15 4-4 3 2 6-7"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M16 6h3v3"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function EmptyStrategyIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="m12 3 9 5-9 5-9-5 9-5Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path
        d="m3 12 9 5 9-5M3 16l9 5 9-5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function HomePage({
  BASE_URL,
  isGuest = false,
  strategies = [],
  currencies: suppliedCurrencies,
  strategiesLoading = false,
  strategiesError = "",
  onCreateStrategy,
  onEditExisting,
  onBacktestStrategy,
  onEditStrategy,
  onRunBacktest,
  onOpenWiki,
  onOpenPaperTrading,
  onOpenAutomatedTrading
}) {
  const [expandedStep, setExpandedStep] = useState(null);
  const wideScreen = useWideScreen();
  const [loadedCurrencies, setLoadedCurrencies] = useState([]);

  const currencies =
    suppliedCurrencies?.length > 0
      ? suppliedCurrencies
      : loadedCurrencies;

  // Load currencies when they are not supplied by the parent.
  useEffect(() => {
    if (!BASE_URL || suppliedCurrencies?.length > 0) return;

    let cancelled = false;

    async function loadCurrencies() {
      try {
        const response = await apiFetch(`${BASE_URL}/currencies`);

        if (!response.ok) {
          throw new Error("Could not load currencies.");
        }

        const body = await response.json();

        const currencyList = Array.isArray(body)
          ? body
          : body?.items || body?.currencies || [];

        if (!cancelled) {
          setLoadedCurrencies(currencyList);
        }
      } catch (error) {
        console.error("Could not load currencies:", error);
      }
    }

    loadCurrencies();

    return () => {
      cancelled = true;
    };
  }, [BASE_URL, suppliedCurrencies]);

  const workflowSteps = [
    {
      number: "01",
      title: "Create & configure",
      detail:
        "Define the strategy principle first, then select the features and parameters that belong to it."
    },
    {
      number: "02",
      title: "Preview signals",
      detail:
        "Review how your strategy behaves on historical price data before running a full backtest."
    },
    {
      number: "03",
      title: "Run backtest",
      detail:
        "Evaluate historical results using your selected market, timeframe and trading settings."
    },
    {
      number: "04",
      title: "Review & refine",
      detail:
        "Inspect performance and risk metrics, refine your logic and run the workflow again."
    },
    {
      number: "05",
      title: "Paper trade",
      detail:
        "Start a paper-trading session with a saved strategy. It trades on live Kraken prices with virtual money, so you see how it behaves on new data before risking anything."
    },
    {
      number: "06",
      title: "Trade automatically",
      detail:
        "Link your Kraken account and let the strategy place real orders for you, protected by loss limits, a checklist based on your paper results and an emergency stop."
    }
  ];

  return (
    <div className="home-page">

      {/* HERO */}
      <section className="sf-card home-hero">
        <div className="home-hero-copy">
          <span className="sf-label home-hero-eyebrow">
            <i aria-hidden="true" /> Crypto trading strategies · on Kraken
          </span>

          <h1>
            Build, backtest and trade crypto strategies.
          </h1>

          <p className="home-hero-description">
            StratForge is a crypto trading workspace: build strategies, test
            them on historical data, paper trade with virtual money, then let
            them trade automatically on your own Kraken account.
          </p>

          <div className="home-hero-actions">
            <button
              className="sf-button sf-button--primary"
              onClick={onCreateStrategy}
            >
              Configure a strategy <ArrowRightIcon />
            </button>

            <button className="sf-button sf-button--secondary" onClick={onOpenWiki}>
              Learn the workflow <BookIcon />
            </button>
          </div>

          <p className="home-hero-note">
            Backtests use historical data; paper trading uses live prices with
            virtual money; automated trading uses real money.
          </p>

          <HeroMarketCard />
        </div>

        <aside className="workflow-overview">
          <p className="sf-label workflow-overview-label">
            One connected workspace
          </p>

          <h2>
            From an idea to
            <br />
            an informed decision.
          </h2>

          <div className="workflow-overview-list">
            {workflowSteps.map((step, index) => (
              <div key={step.number}>
                <button
                  className="workflow-overview-step"
                  aria-expanded={expandedStep === index}
                  onClick={() =>
                    setExpandedStep(
                      expandedStep === index ? null : index
                    )
                  }
                >
                  <span className="workflow-overview-number">
                    {step.number}
                  </span>

                  <span className="workflow-overview-name">
                    {step.title}
                  </span>

                  <svg
                    className="workflow-overview-arrow"
                    viewBox="0 0 24 24"
                    fill="none"
                    aria-hidden="true"
                  >
                    <path
                      d="m7 10 5 5 5-5"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>

                {expandedStep === index && (
                  <p className="workflow-overview-detail">
                    {step.detail}
                  </p>
                )}
              </div>
            ))}
          </div>
        </aside>
      </section>

      {/* QUICK ACTIONS */}
      <section className="home-section">
        <div className="home-section-heading">
          <h2>What would you like to do?</h2>
        </div>

        <div className="home-action-grid">
          <button
            className="sf-card home-action-card sf-step--build"
            onClick={onCreateStrategy}
          >
            <span className="home-action-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none">
                <path
                  d="M12 5v14M5 12h14"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.8"
                />
              </svg>
            </span>

            <h3>Create New Strategy</h3>
            <p>
              Choose a principle, asset and indicators to define your strategy.
            </p>
            <span className="home-action-link">
              Create strategy <span aria-hidden="true">→</span>
            </span>
          </button>

          <button
            className="sf-card home-action-card sf-step--preview"
            onClick={onEditExisting}
            disabled={!isGuest && !strategies.length}
          >
            <span className="home-action-icon" aria-hidden="true">
              <EditIcon />
            </span>

            <h3>Edit Existing</h3>
            <p>
              Load a saved strategy and refine its logic and parameters.
            </p>
            <span className="home-action-link">
              Edit strategy <span aria-hidden="true">→</span>
            </span>
          </button>

          <button
            className="sf-card home-action-card sf-step--backtest"
            onClick={onBacktestStrategy}
            disabled={!isGuest && !strategies.length}
          >
            <span className="home-action-icon" aria-hidden="true">
              <BacktestIcon />
            </span>

            <h3>Backtest Strategy</h3>
            <p>
              Evaluate historical performance and understand strategy risk.
            </p>
            <span className="home-action-link">
              Run backtest <span aria-hidden="true">→</span>
            </span>
          </button>

          <button
            className="sf-card home-action-card sf-step--review"
            onClick={onOpenWiki}
          >
            <span className="home-action-icon" aria-hidden="true">
              <BookIcon />
            </span>

            <h3>Wiki / learn the workflow</h3>
            <p>
              Learn the steps, indicators and metrics before you begin.
            </p>
            <span className="home-action-link">
              Open Wiki <span aria-hidden="true">→</span>
            </span>
          </button>
        </div>
      </section>

      {/* PAPER TRADING */}
      <section className="sf-card home-paper" aria-labelledby="home-paper-title">
        <div className="home-paper-copy">
          <span className="sf-label home-paper-eyebrow">
            <i aria-hidden="true" /> Live market data · virtual money
          </span>
          <h2 id="home-paper-title">Paper trading: the step after a backtest</h2>
          <p>
            A good backtest only shows how a strategy did in the past. Paper
            trading runs the same strategy on live Kraken prices, candle by
            candle, with virtual money. Orders fill at the live bid/ask plus
            your fees and slippage, so you see how it performs on data it has
            never seen. No real orders are sent.
          </p>
          <ul className="home-paper-facts">
            <li><strong>Backtest</strong> Historical data, results in seconds.</li>
            <li><strong>Paper trading</strong> Live data, results build up over time.</li>
          </ul>
          <p className="home-paper-note home-paper-note--next">
            Happy with the results? Use <strong>Go live</strong> on a paper session
            to continue with Automated Trading.
          </p>
          <button
            type="button"
            className="sf-button sf-button--primary"
            onClick={onOpenPaperTrading}
          >
            Open paper trading <ArrowRightIcon />
          </button>
          {!isGuest && !strategiesLoading && strategies.length === 0 && (
            <p className="home-paper-note">
              You need a saved strategy first. Create one, then start a session.
            </p>
          )}
        </div>

        <ol className="home-paper-steps">
          {PAPER_STEPS.map((step) => (
            <li key={step.number} className={"home-paper-step"}>
              <span className="sf-step-number">{step.number}</span>
              <span>
                <strong>{step.title}</strong>
                <span>{step.text}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>

      {/* AUTOMATED TRADING */}
      <section className="sf-card home-paper home-live" aria-labelledby="home-live-title">
        <div className="home-paper-copy">
          <span className="sf-label home-paper-eyebrow home-live-eyebrow">
            <i aria-hidden="true" /> Real orders · your own Kraken account
          </span>
          <h2 id="home-live-title">Automated trading: the step after paper trading</h2>
          <p>
            When a strategy holds up in paper trading, StratForge can run it
            for you with real money. It places the orders on your own Kraken
            account with an API key that cannot withdraw funds. Every order is
            checked against your loss and order limits first, and the session
            pauses by itself when something looks wrong.
          </p>
          <ul className="home-paper-facts">
            <li><strong>Paper trading</strong> Virtual money, no risk.</li>
            <li><strong>Automated trading</strong> Real money, same strategy code.</li>
          </ul>
          <button
            type="button"
            className="sf-button sf-button--secondary"
            onClick={onOpenAutomatedTrading}
          >
            Open automated trading <ArrowRightIcon />
          </button>
          <p className="home-paper-note">
            Only trade with money you can afford to lose. Past results do not
            guarantee future profits.
          </p>
        </div>

        <ol className="home-paper-steps">
          {LIVE_STEPS.map((step) => (
            <li key={step.number} className={"home-paper-step"}>
              <span className="sf-step-number">{step.number}</span>
              <span>
                <strong>{step.title}</strong>
                <span>{step.text}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>

      {/* SHOWCASE: scroll story on wide screens, the film on small ones */}
      {wideScreen ? (
        <ScrollStory onStart={onCreateStrategy} />
      ) : (
        <ShowcaseVideo autoPlay={isGuest} onStart={onCreateStrategy} />
      )}

      {/* SAVED STRATEGIES */}
      {!isGuest && (
      <section className="research-section">
        <div className="home-section-heading">
          <div>
            <h2>Your strategies</h2>
            <p>
              Manage your configured strategies and continue your research.
            </p>
          </div>
        </div>

        {strategiesLoading ? (
          <div className="research-empty-card">
            <p>Loading your saved strategies...</p>
          </div>
        ) : strategiesError ? (
          <div className="research-empty-card" role="alert">
            <div className="research-empty-copy">
              <div>
                <h3>Could not load strategies</h3>
                <p>{strategiesError}</p>
              </div>
            </div>

            <button
              className="sf-button sf-button--primary"
              onClick={() => window.location.reload()}
            >
              Retry
            </button>
          </div>
        ) : strategies.length === 0 ? (
          <div className="research-empty-card">
            <div className="research-empty-copy">
              <span className="research-empty-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none">
                  <path
                    d="m12 3 9 5-9 5-9-5 9-5Z"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinejoin="round"
                  />
                  <path
                    d="m3 12 9 5 9-5M3 16l9 5 9-5"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>

              <span>
                <h3>No strategies created yet</h3>
                <p>
                  Create and configure your first strategy. Your saved strategies
                  will appear here so you can edit or backtest them.
                </p>
              </span>
            </div>

            <button
              className="sf-button sf-button--primary"
              onClick={onCreateStrategy}
            >
              Create a strategy <span aria-hidden="true">→</span>
            </button>
          </div>
        ) : (
          <div className="saved-strategies-list">
            {strategies.map((strategy) => {
              const features = getEnabledFeatures(strategy);

              return (
                <article className="sf-card saved-strategy-card" key={strategy.id}>
                  <div className="saved-strategy-header">
                    <div className="saved-strategy-title">
                      <h3 title={getStrategyTitle(strategy)}>
                        {getStrategyTitle(strategy)}
                      </h3>

                      <span className="saved-strategy-principle">
                        {(strategy.principle || "Strategy").replaceAll("_", " ")}
                      </span>
                    </div>
                  </div>

                  <div className="saved-strategy-details">
                    <div className="saved-strategy-detail">
                      <span>Currency</span>
                      <strong>
                        {getStrategyCurrency(strategy, currencies)}
                      </strong>
                    </div>

                    <div className="saved-strategy-detail">
                      <span>Timeframe</span>
                      <strong>
                        {strategy.timeframe || "Not specified"}
                      </strong>
                    </div>
                  </div>

                  <div className="saved-strategy-actions">
                    <button
                      type="button"
                      className="sf-button sf-button--secondary"
                      onClick={() => onEditStrategy(strategy.id)}
                    >
                      Edit strategy
                    </button>

                    <button
                      type="button"
                      className="sf-button sf-button--soft"
                      onClick={() => onRunBacktest(strategy.id)}
                    >
                      Backtest strategy
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
      )}
    </div>
  );
}

export default HomePage;