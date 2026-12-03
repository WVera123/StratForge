
import React from "react";
import usePagination from "../hooks/usePagination";
import Pagination from "../helpers/Pagination";

const ITEMS_PER_PAGE = 10;

const money = (value, currency = "USD") => {
  if (value === null || value === undefined || value === "") {
    return "—";
  }

  const n = Number(value);

  return Number.isFinite(n)
    ? new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 4,
    }).format(n)
    : "—";
};

const formatDate = (value) => {
  if (!value) return "—";

  let dateValue = value;

  // Support Unix timestamps in seconds and milliseconds.
  if (
    typeof value === "number" ||
    /^\d+(\.\d+)?$/.test(String(value))
  ) {
    const numeric = Number(value);
    dateValue = numeric < 1e12 ? numeric * 1000 : numeric;
  }

  const date = new Date(dateValue);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString();
};

const getInstrumentName = (trade, currencies) => {
  const directSymbol =
    trade.symbol ??
    trade.instrument_symbol ??
    trade.instrument;

  if (directSymbol && typeof directSymbol === "string") {
    return directSymbol;
  }

  const instrumentId =
    trade.instrument_id ??
    trade.instrumentId;

  if (instrumentId == null) return "—";

  const currency = currencies.find(
    (item) => String(item.id) === String(instrumentId)
  );

  if (!currency) {
    return `Unknown (${instrumentId})`;
  }

  if (currency.base_asset && currency.quote_asset) {
    return `${currency.base_asset}${currency.quote_asset}`;
  }

  return currency.symbol ?? `Unknown (${instrumentId})`;
};

export default function TradeHistory({
  trades = [],
  currencies = [],
  onSelect,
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
    items: trades,
    pageSize: ITEMS_PER_PAGE,
  });

  if (!trades.length) {
    return (
      <div className="sf-empty">
        <strong>No completed trades yet</strong>
        <span>
          Executed and closed trades will be listed here.
        </span>
      </div>
    );
  }

  return (
    <div>
      <div className="sf-table-wrap">
        <table className="sf-table">
          <thead>
            <tr>
              <th>Instrument</th>
              <th>Action</th>
              <th>Quantity</th>
              <th>Entry price</th>
              <th>Exit price</th>
              <th>Fees</th>
              <th>Realised PnL</th>
              <th>Closed at</th>
            </tr>
          </thead>

          <tbody>
            {paginatedItems.map((trade, index) => {
              const pnl = Number(
                trade.net_pnl ??
                trade.pnl ??
                trade.realized_pnl ??
                trade.realised_pnl
              );

              const action = String(
                trade.action ??
                trade.side ??
                trade.direction ??
                "—"
              ).toLowerCase();

              const entryPrice =
                trade.entry_price ??
                trade.average_entry_price ??
                trade.entry_fill_price ??
                trade.open_price;

              const exitPrice =
                trade.exit_price ??
                trade.exit_fill_price ??
                trade.close_price ??
                trade.price;

              const fees =
                trade.total_fees ??
                trade.fees ??
                trade.fee;

              const closedAt =
                trade.closed_at ??
                trade.exit_timestamp ??
                trade.close_timestamp ??
                trade.timestamp;

              const currency = trade.currency ?? "USD";

              const pnlValue =
                trade.net_pnl ??
                trade.pnl ??
                trade.realized_pnl ??
                trade.realised_pnl;

              return (
                <tr
                  key={
                    trade.id ??
                    trade.trade_id ??
                    `${startIndex}-${index}`
                  }
                  onClick={() => onSelect?.(trade)}
                  className={
                    onSelect
                      ? "sf-table-row--clickable"
                      : ""
                  }
                >
                  <td className="sf-table__primary">
                    {getInstrumentName(trade, currencies)}
                  </td>

                  <td>
                    <span
                      className={`sf-side sf-side--${action === "sell" ||
                          action === "short"
                          ? "short"
                          : "long"
                        }`}
                    >
                      {action}
                    </span>
                  </td>

                  <td>
                    {trade.quantity ?? trade.size ?? "—"}
                  </td>

                  <td>{money(entryPrice, currency)}</td>

                  <td>{money(exitPrice, currency)}</td>

                  <td>{money(fees, currency)}</td>

                  <td
                    className={
                      Number.isFinite(pnl)
                        ? pnl > 0
                          ? "sf-value--positive"
                          : pnl < 0
                            ? "sf-value--negative"
                            : ""
                        : ""
                    }
                  >
                    {money(pnlValue, currency)}
                  </td>

                  <td>{formatDate(closedAt)}</td>
                </tr>
              );
            })}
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
        itemLabel="trades"
      />
    </div>
  );
}
