
import React from "react";

const formatDate = (value) => {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString();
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

  if (!currency) return `Unknown (${instrumentId})`;

  return currency.base_asset && currency.quote_asset
    ? `${currency.base_asset}${currency.quote_asset}`
    : currency.symbol ?? `Unknown (${instrumentId})`;
};

export default function OpenOrders({
  orders = [],
  currencies = [],
}) {
  if (!orders.length) {
    return (
      <div className="sf-empty">
        <strong>No open orders</strong>
        <span>Pending orders will appear here if your execution model creates them.</span>
      </div>
    );
  }

  return (
    <div className="sf-table-wrap">
      <table className="sf-table">
        <thead>
          <tr>
            <th>Instrument</th>
            <th>Type</th>
            <th>Side</th>
            <th>Quantity</th>
            <th>Limit price</th>
            <th>Status</th>
            <th>Created</th>
          </tr>
        </thead>

        <tbody>
          {orders.map((order, index) => (
            <tr key={order.id ?? order.order_id ?? index}>
              <td className="sf-table__primary">
                {getInstrumentName(order, currencies)}
              </td>

              <td>{order.order_type ?? order.type ?? "—"}</td>

              <td>{order.side ?? order.action ?? "—"}</td>

              <td>{order.quantity ?? order.size ?? "—"}</td>

              <td>
                {order.limit_price ??
                  order.price ??
                  order.reference_price ??
                  order.fill_price ??
                  "—"}
              </td>

              <td>
                <span className="sf-status sf-status--neutral">
                  {order.status ?? "Pending"}
                </span>
              </td>

              <td>
                {formatDate(order.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
