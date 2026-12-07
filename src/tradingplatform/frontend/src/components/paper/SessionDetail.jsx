import React, { useState } from "react";

import PaperTradingChart from "../charts/PaperTradingChart";
import PerformanceOverview from "../PerformanceOverview";
import OpenPositions from "../OpenPositions";
import TradeHistory from "../TradeHistory";
import OpenOrders from "../OpenOrders";
import SessionActivity from "../SessionActivity";
import SessionHeader from "./SessionHeader";
import { fmtDateTime } from "./paperUtils";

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
  busy,
  onPause,
  onResume,
  onStop,
  onRunAgain,
  onOpenSettings,
  onSelectTrade,
  onSelectPosition,
}) {
  const [activeTab, setActiveTab] = useState("trades");
  const [focusedOrder, setFocusedOrder] = useState(null);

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
    <div className="pt-detail">
      <SessionHeader
        session={session}
        name={name}
        market={market}
        busy={busy}
        onPause={onPause}
        onResume={onResume}
        onStop={onStop}
        onRunAgain={onRunAgain}
        onOpenSettings={onOpenSettings}
      />

      {chartLoading && candles.length === 0 ? (
        <div className="sf-card pt-module sf-chart-placeholder">Loading chart data…</div>
      ) : candles.length === 0 ? (
        <div className="sf-card pt-module sf-chart-placeholder">
          {chartError ||
            `No chart data yet. The first candle appears after the next ${session.timeframe} candle closes.`}
        </div>
      ) : (
        <PaperTradingChart
          candles={candles}
          markers={chartMarkers}
          symbol={market}
          timeframe={session.timeframe}
          isLive={session.status === "running"}
          loading={chartLoading}
          error={chartError}
          focusedOrder={focusedOrder}
          onClearFocus={() => setFocusedOrder(null)}
        />
      )}

      <div className="sf-card pt-module">
        <PerformanceOverview performance={performance} initialCapital={session.initial_capital} />
      </div>

      <section className="sf-card pt-module">
        <div className="paper-section__heading">
          <div>
            <h2>Open positions</h2>
            <p>Valued at the latest price; keeps updating while the session is paused.</p>
          </div>
          <span className="sf-count">{positions.length}</span>
        </div>
        <OpenPositions positions={positions} currencies={currencies} onSelect={onSelectPosition} />
      </section>

      <section className="sf-card pt-module">
        <div className="paper-section__heading">
          <div>
            <h2>Activity</h2>
            <p>Trades, orders and events for this session.</p>
          </div>
        </div>

        <div className="pt-activity-tabs">
          <div className="sf-tabs" role="tablist" aria-label="Paper trading activity">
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
            <span className="pt-hint pt-hint--amber">Click an order to show its signal in the price chart ↑</span>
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
          />
        )}

        {activeTab === "activity" && <SessionActivity activity={activity} />}
      </section>
    </div>
  );
}
