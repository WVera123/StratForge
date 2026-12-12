import React, { useState } from "react";

import SessionChart from "../charts/SessionChart";
import PerformanceOverview from "../PerformanceOverview";
import OpenPositions from "../OpenPositions";
import TradeHistory from "../TradeHistory";
import OpenOrders from "../OpenOrders";
import SessionActivity from "../SessionActivity";
import SessionHeader from "./SessionHeader";
import MinimumOrderWarning from "../MinimumOrderWarning";
import ShadowComparison from "../live/ShadowComparison";
import { fmtDateTime, instrumentName } from "./sessionUtils";

// Id of the newest skipped order the user has seen, per session, so closing
// the warning keeps it closed until a new order is skipped.
const SKIPPED_SEEN_KEY = "sf_skipped_order_seen_";
const MAX_LISTED_SKIPS = 3;

function readSeenSkip(sessionId) {
  try {
    return Number(window.localStorage.getItem(SKIPPED_SEEN_KEY + sessionId)) || 0;
  } catch {
    return 0;
  }
}

function storeSeenSkip(sessionId, id) {
  try {
    window.localStorage.setItem(SKIPPED_SEEN_KEY + sessionId, String(id));
  } catch {
    // Storage blocked: the warning stays closed for this visit only.
  }
}

const ACTIVITY_TABS = [
  { key: "trades", label: "Trades" },
  { key: "orders", label: "Orders" },
  { key: "activity", label: "Log" },
];

// Right column: everything about the selected session, as separate modules.
export default function SessionDetail({
  session,
  name,
  market,
  currencies,
  candles,
  chartLoading,
  chartError,
  chartMarkers,
  performance,
  positions,
  trades,
  orders,
  activity,
  skippedOrders = [],
  shadow = null,
  busy,
  onPause,
  onResume,
  onStop,
  onRunAgain,
  onGoLive,
  onOpenSettings,
  onSelectTrade,
  onSelectPosition,
  live = false,
}) {
  const [activeTab, setActiveTab] = useState("trades");
  const [focusedOrder, setFocusedOrder] = useState(null);
  const [seenSkipId, setSeenSkipId] = useState(() => readSeenSkip(session.id));

  const newSkips = skippedOrders.filter((event) => Number(event.id) > seenSkipId);

  const dismissSkips = () => {
    const newestId = Math.max(...skippedOrders.map((event) => Number(event.id) || 0));
    storeSeenSkip(session.id, newestId);
    setSeenSkipId(newestId);
  };

  const selectOrder = (order) => {
    const side = String(order.side ?? "").toLowerCase();
    const price = Number(order.fill_price ?? order.reference_price);

    setFocusedOrder({
      id: order.id,
      timestamp: order.candle_timestamp ?? order.created_at,
      side,
      label: `Order #${order.id}`,
      detail: [
        side ? side.charAt(0).toUpperCase() + side.slice(1) : null,
        fmtDateTime(order.candle_timestamp ?? order.created_at),
        Number.isFinite(price) ? `filled at ${price.toLocaleString(undefined, { maximumFractionDigits: 8 })}` : null,
        order.signal ? `signal: ${String(order.signal).replaceAll("_", " ")}` : null,
      ].filter(Boolean).join(" · "),
    });
  };

  return (
    <div className="ts-detail">
      <SessionHeader
        session={session}
        name={name}
        market={market}
        busy={busy}
        onPause={onPause}
        onResume={onResume}
        onStop={onStop}
        onRunAgain={onRunAgain}
        onGoLive={onGoLive}
        onOpenSettings={onOpenSettings}
        live={live}
      />

      {newSkips.length > 0 && (
        <MinimumOrderWarning
          title={newSkips.length === 1 ? "An order was too small" : `${newSkips.length} orders were too small`}
          onDismiss={dismissSkips}
        >
          These orders were not placed because they were below the exchange minimum order for the pair.
          <ul>
            {newSkips.slice(0, MAX_LISTED_SKIPS).map((event) => (
              <li key={event.id}>
                {fmtDateTime(event.created_at)}: {event.description}
              </li>
            ))}
          </ul>
          {newSkips.length > MAX_LISTED_SKIPS && (
            <div>{newSkips.length - MAX_LISTED_SKIPS} more in the session log.</div>
          )}
        </MinimumOrderWarning>
      )}

      {chartLoading && candles.length === 0 ? (
        <div className="sf-card ts-module sf-chart-placeholder">Loading chart data…</div>
      ) : candles.length === 0 ? (
        <div className="sf-card ts-module sf-chart-placeholder">
          {chartError ||
            `No chart data yet. The first candle appears after the next ${session.timeframe} candle closes.`}
        </div>
      ) : (
        <SessionChart
          candles={candles}
          markers={chartMarkers}
          symbol={market}
          firstSymbol={instrumentName(session.instrument_id, currencies)}
          secondSymbol={session.instrument2_id != null ? instrumentName(session.instrument2_id, currencies) : undefined}
          timeframe={session.timeframe}
          isLive={session.status === "running"}
          loading={chartLoading}
          error={chartError}
          focusedOrder={focusedOrder}
          onClearFocus={() => setFocusedOrder(null)}
        />
      )}

      <div className="sf-card ts-module">
        <PerformanceOverview performance={performance} initialCapital={session.initial_capital} />
      </div>

      {live && <ShadowComparison shadow={shadow} currencies={currencies} />}

      <section className="sf-card ts-module">
        <div className="session-section__heading">
          <div>
            <h2>Open positions</h2>
            <p>Valued at the latest price; keeps updating while the session is paused.</p>
          </div>
          <span className="sf-count">{positions.length}</span>
        </div>
        <OpenPositions positions={positions} currencies={currencies} onSelect={onSelectPosition} />
      </section>

      <section className="sf-card ts-module">
        <div className="session-section__heading">
          <div>
            <h2>Activity</h2>
            <p>Trades, orders and events for this session.</p>
          </div>
        </div>

        <div className="ts-activity-tabs">
          <div className="sf-tabs" role="tablist" aria-label={live ? "Live trading activity" : "Paper trading activity"}>
            {ACTIVITY_TABS.map((tab) => (
              <button
                key={tab.key}
                type="button"
                role="tab"
                className={activeTab === tab.key ? "is-active" : ""}
                aria-selected={activeTab === tab.key}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
              </button>
            ))}
          </div>
          {activeTab === "orders" && orders.length > 0 && (
            <span className="sf-hint sf-hint--amber">Click an order to show its signal in the price chart ↑</span>
          )}
        </div>

        {activeTab === "trades" && (
          <TradeHistory trades={trades} currencies={currencies} onSelect={onSelectTrade} />
        )}

        {activeTab === "orders" && (
          <OpenOrders
            orders={orders}
            currencies={currencies}
            onSelect={selectOrder}
            selectedOrderId={focusedOrder?.id}
            live={live}
          />
        )}

        {activeTab === "activity" && <SessionActivity activity={activity} />}
      </section>
    </div>
  );
}
