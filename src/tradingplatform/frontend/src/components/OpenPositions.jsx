
import React from "react";

const money = (value, currency = "USD") => {
  if (value === null || value === undefined || value === "") return "—";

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

  if (typeof value === "number" || /^\d+(\.\d+)?$/.test(String(value))) {
    const numeric = Number(value);
    dateValue = numeric < 1e12 ? numeric * 1000 : numeric;
  }

  const date = new Date(dateValue);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString();
};

const getInstrumentName = (position, currencies) => {
  const directSymbol =
    position.symbol ??
    position.instrument_symbol ??
    position.instrument;

  if (directSymbol && typeof directSymbol === "string") {
    return directSymbol;
  }

  const instrumentId =
    position.instrument_id ??
    position.instrumentId;

  if (instrumentId == null) return "—";

  const currency = currencies.find(
    (item) => String(item.id) === String(instrumentId)
  );

  if (!currency) return `Unknown (${instrumentId})`;

  return currency.base_asset && currency.quote_asset
    ? `${currency.base_asset}${currency.quote_asset}`
    : currency.symbol ?? `Unknown (${instrumentId})`;
};

export default function OpenPositions({
  positions = [],
  currencies = [],
  onSelect,
}) {
  if (!positions.length) {
    return (
      <div className="sf-empty">
        <strong>No open positions</strong>
        <span>When your strategy opens a position, it will appear here.</span>
      </div>
    );
  }

  return (
    <div className="sf-table-wrap">
      <table className="sf-table">
        <thead>
          <tr>
            <th>Instrument</th>
            <th>Side</th>
            <th>Quantity</th>
            <th>Entry price</th>
            <th>Current price</th>
            <th>Unrealized PnL</th>
            <th>Opened</th>
          </tr>
        </thead>

        <tbody>
          {positions.map((position, index) => {
            const pnl =
              position.realized_pnl ??
              position.unrealized_pnl;

            const side = String(
              position.side ?? position.direction ?? "—"
            ).toLowerCase();

            return (
              <tr
                key={position.id ?? `${position.symbol}-${index}`}
                onClick={() => onSelect?.(position)}
                className={onSelect ? "sf-table-row--clickable" : ""}
              >
                <td className="sf-table__primary">
                  {getInstrumentName(position, currencies)}
                </td>

                <td>
                  <span
                    className={`sf-side sf-side--${side === "short" ? "short" : "long"
                      }`}
                  >
                    {side}
                  </span>
                </td>

                <td>
                  {position.quantity ?? "—"}
                </td>

                <td>
                  {money(
                    position.average_entry_price
                  )}
                </td>

                <td>
                  {money(
                    position.current_price
                  )}
                </td>

                <td
                  className={
                    Number(pnl) > 0
                      ? "sf-value--positive"
                      : Number(pnl) < 0
                        ? "sf-value--negative"
                        : ""
                  }
                >
                  {money(pnl, position.currency ?? "USD")}
                </td>

                <td>
                  {formatDate(
                    position.updated_at
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
