
import React from "react";
import usePagination from "../hooks/usePagination";
import Pagination from "../helpers/Pagination";

const ITEMS_PER_PAGE = 10;

const formatDate = (value) => {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString();
};

const formatPrice = (value) => {
  const number = Number(value);
  return value == null || !Number.isFinite(number)
    ? "—"
    : number.toLocaleString(undefined, { maximumFractionDigits: 8 });
};

const getInstrumentName = (order, currencies) => {
  const directSymbol =
    order.symbol ??
    order.instrument_symbol ??
    order.instrument;

  if (directSymbol && typeof directSymbol === "string") {
    return directSymbol;
  }

  const instrumentId =
    order.instrument_id ??
    order.instrumentId;

  if (instrumentId == null) return "—";

  const currency = currencies.find(
    (item) => String(item.id) === String(instrumentId)
  );

  if (!currency) {
    return `Unknown (${instrumentId})`;
  }

  return currency.base_asset && currency.quote_asset
    ? `${currency.base_asset}${currency.quote_asset}`
    : currency.symbol ?? `Unknown (${instrumentId})`;
};

const formatDeviation = (value) => {
  const number = Number(value);
  if (value == null || !Number.isFinite(number)) return "—";
  return `${number > 0 ? "+" : ""}${number.toFixed(3)}%`;
};

// Live orders: the actual fill against the expected price of the fill model
// (AT-10). A positive deviation is worse for the user.
function LiveOrderCells({ order }) {
  const deviation = Number(order.price_deviation_pct);

  return (
    <>
      <td>{formatPrice(order.expected_price)}</td>
      <td>{formatPrice(order.fill_price)}</td>
      <td className={Number.isFinite(deviation) && deviation > 0 ? "sf-value--negative" : undefined}>
        {formatDeviation(order.price_deviation_pct)}
      </td>
      <td>{order.fill_price != null ? formatPrice(order.fee) : "—"}</td>
    </>
  );
}

// onSelect (optional) makes rows clickable; trading sessions use it to show the
// order's signal in the price chart.
export default function OpenOrders({
  orders = [],
  currencies = [],
  onSelect,
  selectedOrderId,
  live = false,
}) {
  const {
    currentPage,
    totalPages,
    paginatedItems,
    startIndex,
    endIndex,
    totalItems,
    goToPage,
  } = usePagination({
    items: orders,
    pageSize: ITEMS_PER_PAGE,
  });

  if (!orders.length) {
    return (
      <div className="sf-empty">
        <strong>No open orders</strong>
        <span>
          Pending orders will appear here if your execution model creates them.
        </span>
      </div>
    );
  }

  return (
    <div className="sf-orders-container">
      <div className="sf-table-wrap">
        <table className="sf-table">
          <thead>
            <tr>
              <th>Instrument</th>
              <th>Type</th>
              <th>Side</th>
              <th>Quantity</th>
              {live ? (
                <>
                  <th>Expected</th>
                  <th>Filled at</th>
                  <th>Deviation</th>
                  <th>Fee</th>
                </>
              ) : (
                <>
                  <th>Price</th>
                  <th>Bid / Ask</th>
                  <th>Source</th>
                </>
              )}
              <th>Status</th>
              <th>Created</th>
            </tr>
          </thead>

          <tbody>
            {paginatedItems.map((order, index) => (
              <tr
                key={
                  order.id ??
                  order.order_id ??
                  `${startIndex}-${index}`
                }
                className={onSelect ? "sf-table-row--clickable" : undefined}
                onClick={onSelect ? () => onSelect(order) : undefined}
                onKeyDown={
                  onSelect
                    ? (event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        onSelect(order);
                      }
                    }
                    : undefined
                }
                tabIndex={onSelect ? 0 : undefined}
                aria-selected={
                  onSelect
                    ? order.id != null && String(order.id) === String(selectedOrderId)
                    : undefined
                }
                title={onSelect ? "Show this order's signal in the price chart" : undefined}
              >
                <td className="sf-table__primary">
                  {getInstrumentName(order, currencies)}
                </td>

                <td>
                  {order.order_type ?? order.type ?? "—"}
                </td>

                <td>
                  {order.side ?? order.action ?? "—"}
                  {/* A short goes through Kraken spot margin (6.2.2). */}
                  {live && order.leverage ? (
                    <span className="lt-margin-tag" title={`Spot margin, leverage ${order.leverage}`}>
                      {order.reduce_only ? "close short" : "short"}
                    </span>
                  ) : null}
                </td>

                <td>
                  {order.quantity ?? order.size ?? "—"}
                </td>

                {live ? (
                  <LiveOrderCells order={order} />
                ) : (
                  <>
                    <td>
                      {order.limit_price ??
                        order.price ??
                        order.reference_price ??
                        order.fill_price ??
                        "—"}
                    </td>

                    <td>
                      {order.bid != null || order.ask != null
                        ? `${formatPrice(order.bid)} / ${formatPrice(order.ask)}`
                        : "—"}
                    </td>

                    <td>{order.price_source ?? "—"}</td>
                  </>
                )}

                <td title={order.status_reason ?? undefined}>
                  <span className="sf-status sf-status--neutral">
                    {String(order.status ?? "Pending").replaceAll("_", " ")}
                  </span>
                </td>

                <td>{formatDate(order.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Pagination
        currentPage={currentPage}
        totalPages={totalPages}
        startIndex={startIndex}
        endIndex={endIndex}
        totalItems={totalItems}
        onPageChange={goToPage}
        itemLabel="orders"
      />
    </div>
  );
}
