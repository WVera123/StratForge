
import React, { useState, useMemo } from "react";
import usePagination from "../hooks/usePagination";
import Pagination from "../helpers/Pagination";
import InfoTip from "./InfoTip";
import { currencySign } from "./sessions/sessionUtils";

const ITEMS_PER_PAGE = 10;

// Spot (rule-based) backtests record "buy"/"sell"; on screen these are a long
// entry and an exit, like every other strategy.
function displayAction(action) {
    const value = String(action || "").toLowerCase();
    if (value === "buy") return "long";
    if (value === "sell") return "exit";
    return value || "exit";
}

function formatExitReason(reason) {
    const mapping = {
        target: "Target Reversion",
        stop: "Stop Loss Hit",
        time: "Time Limit Reached",
        force_close: "System Force Close",
        ruin: "Account Depleted",
    };

    return mapping[reason] || reason;
}

function isExitAction(action) {
    return action === "sell" || action === "exit";
}

// Signed amount, so a loss reads as "-$30.00" and a profit as "+$12.50".
function formatPnl(value, currency = "USD") {
    const number = Number(value || 0);
    const sign = currencySign(currency);
    const amount = Math.abs(number).toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    });
    if (number > 0) return `+${sign}${amount}`;
    if (number < 0) return `-${sign}${amount}`;
    return `${sign}${amount}`;
}

function pnlTone(value) {
    const number = Number(value || 0);
    if (number > 0) return "sf-value--positive";
    if (number < 0) return "sf-value--negative";
    return "";
}

function TradeLogTable({
    trades,
    title,
    isPairs,
    symA,
    symB,
    onTradeClick,
    selectedTrade,
    hint,
    hintTone,
    currency = "USD",
}) {
    const [filter, setFilter] = useState("all");

    const [sortConfig, setSortConfig] = useState({
        key: null,
        direction: null,
    });

    const [hoveredRow, setHoveredRow] = useState(null);

    // Sum of the closed trades (net of fees and slippage) over all trades,
    // independent of the filter.
    const netPnl = useMemo(
        () => (trades || [])
            .filter((t) => isExitAction(t.action))
            .reduce((sum, t) => sum + Number(t.pnl || 0), 0),
        [trades]
    );

    const processedTrades = useMemo(() => {
        if (!trades) return [];

        let filtered = trades.filter((t) => {
            if (filter === "long") return displayAction(t.action) === "long";

            if (filter === "short") return displayAction(t.action) === "short";

            if (filter === "exit") return displayAction(t.action) === "exit";

            if (filter === "win") {
                return Number(t.pnl || 0) > 0;
            }

            if (filter === "loss") {
                return Number(t.pnl || 0) < 0;
            }

            return true;
        });

        if (sortConfig.key && sortConfig.direction) {
            filtered.sort((a, b) => {
                let aValue = a[sortConfig.key];
                let bValue = b[sortConfig.key];

                if (sortConfig.key === "timestamp") {
                    aValue = new Date(a.timestamp).getTime();
                    bValue = new Date(b.timestamp).getTime();
                } else if (
                    [
                        "price",
                        "quantity",
                        "quantity_b",
                        "fees",
                        "pnl",
                        "equity_after",
                    ].includes(sortConfig.key)
                ) {
                    aValue = Number(aValue || 0);
                    bValue = Number(bValue || 0);
                } else {
                    aValue = String(aValue || "").toLowerCase();
                    bValue = String(bValue || "").toLowerCase();
                }

                if (aValue < bValue) {
                    return sortConfig.direction === "asc" ? -1 : 1;
                }

                if (aValue > bValue) {
                    return sortConfig.direction === "asc" ? 1 : -1;
                }

                return 0;
            });
        }

        return filtered;
    }, [trades, filter, sortConfig]);

    const {
        currentPage,
        totalPages,
        paginatedItems: currentTrades,
        startIndex,
        endIndex,
        totalItems,
        goToPage,
    } = usePagination({
        items: processedTrades,
        pageSize: ITEMS_PER_PAGE,
    });

    const handleSort = (key) => {
        let direction = "asc";

        if (
            sortConfig.key === key &&
            sortConfig.direction === "asc"
        ) {
            direction = "desc";
        } else if (
            sortConfig.key === key &&
            sortConfig.direction === "desc"
        ) {
            direction = null;
        }

        setSortConfig({ key, direction });
    };

    const getSortClass = (key) => {
        if (
            sortConfig.key !== key ||
            !sortConfig.direction
        ) {
            return "sortable-header";
        }

        return sortConfig.direction === "asc"
            ? "sortable-header sort-asc"
            : "sortable-header sort-desc";
    };

    if (!trades || trades.length === 0) {
        return (
            <p className="empty-trades-message">
                No trades executed in {title}.
            </p>
        );
    }

    return (
        <div className="sf-card trade-log-card">
            <div className="trade-log-header-row">
                <div className="trade-log-title">
                    <h4>{title}</h4>
                    <span className="trade-log-net">
                        Net PnL{" "}
                        <strong className={`trade-pnl ${pnlTone(netPnl)}`}>
                            {formatPnl(netPnl, currency)}
                        </strong>
                    </span>
                    {hint && <span className={"sf-hint"}>{hint}</span>}
                </div>

                <select
                    className="trade-log-filter-select"
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                >
                    <option value="all">All Trades</option>
                    <option value="long">Long Entries</option>
                    <option value="short">Short Entries</option>
                    <option value="exit">Exits</option>
                    <option value="win">Winning Trades</option>
                    <option value="loss">Losing Trades</option>
                </select>
            </div>

            <div className="sf-table-wrap trade-log-table-container">
                {processedTrades.length === 0 ? (
                    <p className="empty-trades-message trade-log-empty-filtered">
                        No trades match the selected filter.
                    </p>
                ) : (
                    <>
                        <table className="sf-table trade-log-table">
                            <thead>
                                <tr>
                                    <th
                                        className={`nowrap ${getSortClass("timestamp")}`}
                                        onClick={() => handleSort("timestamp")}
                                    >
                                        Date
                                    </th>

                                    <th
                                        className={getSortClass("action")}
                                        onClick={() => handleSort("action")}
                                    >
                                        Action
                                    </th>

                                    {isPairs ? (
                                        <>
                                            <th
                                                className={getSortClass("quantity")}
                                                onClick={() => handleSort("quantity")}
                                            >
                                                {symA} Holdings
                                            </th>

                                            <th
                                                className={getSortClass("quantity_b")}
                                                onClick={() => handleSort("quantity_b")}
                                            >
                                                {symB} Holdings
                                            </th>
                                        </>
                                    ) : (
                                        <>
                                            <th
                                                className={getSortClass("price")}
                                                onClick={() => handleSort("price")}
                                            >
                                                Price
                                            </th>

                                            <th
                                                className={getSortClass("quantity")}
                                                onClick={() => handleSort("quantity")}
                                            >
                                                Holdings
                                            </th>
                                        </>
                                    )}

                                    <th
                                        className={getSortClass("fees")}
                                        onClick={() => handleSort("fees")}
                                    >
                                        Fees & Slip.
                                        <InfoTip label="About fees and slippage" text="Exchange fee plus the slippage cost of this fill, using the fee and slippage values from your global settings." />
                                    </th>

                                    <th
                                        className={getSortClass("pnl")}
                                        onClick={() => handleSort("pnl")}
                                    >
                                        PnL
                                    </th>

                                    <th
                                        className={getSortClass("equity_after")}
                                        onClick={() => handleSort("equity_after")}
                                    >
                                        Equity After
                                        <InfoTip label="About equity after" text="Account value (cash plus open positions) right after this trade was filled." />
                                    </th>

                                    <th
                                        className={getSortClass("position_percentage")}
                                        onClick={() => handleSort("position_percentage")}
                                    >
                                        Current Position
                                        <InfoTip label="About current position" text="Share of your equity that is invested after this trade. 0% means the strategy is flat (no open position)." />
                                    </th>
                                </tr>
                            </thead>

                            <tbody>
                                {currentTrades.map((t, idx) => {
                                    const isExit = isExitAction(t.action);

                                    const rowActionClass = displayAction(t.action);

                                    const pnlClass = isExit ? pnlTone(t.pnl) : "";

                                    const qtyAClass =
                                        Number(t.quantity) > 0
                                            ? "sf-value--positive"
                                            : Number(t.quantity) < 0
                                                ? "sf-value--negative"
                                                : "";

                                    const qtyBClass =
                                        Number(t.quantity_b) > 0
                                            ? "sf-value--positive"
                                            : Number(t.quantity_b) < 0
                                                ? "sf-value--negative"
                                                : "";

                                    return (
                                        <tr
                                            key={t.id ?? `${startIndex}-${idx}`}
                                            className={`trade-row-${rowActionClass} ${selectedTrade === t
                                                ? "selected-trade-row"
                                                : ""
                                                }`}
                                            onClick={() =>
                                                onTradeClick && onTradeClick(t)
                                            }
                                            onMouseEnter={() =>
                                                setHoveredRow(idx)
                                            }
                                            onMouseLeave={() =>
                                                setHoveredRow(null)
                                            }
                                            style={{
                                                cursor: "pointer",
                                            }}
                                        >
                                            <td className="nowrap">
                                                {new Date(
                                                    t.timestamp
                                                ).toLocaleString(undefined, {
                                                    year: "numeric",
                                                    month: "2-digit",
                                                    day: "2-digit",
                                                    hour: "2-digit",
                                                    minute: "2-digit",
                                                })}
                                            </td>

                                            <td
                                                className={`trade-action ${rowActionClass}`}
                                            >
                                                {rowActionClass.toUpperCase()}

                                                {t.exit_reason && (
                                                    <small className="trade-log-reason">
                                                        {formatExitReason(t.exit_reason)}
                                                    </small>
                                                )}
                                            </td>

                                            {isPairs ? (
                                                <>
                                                    <td>
                                                        <strong
                                                            className={`trade-pnl ${qtyAClass}`}
                                                        >
                                                            {Number(t.quantity || 0) > 0
                                                                ? "+"
                                                                : ""}
                                                            {Number(t.quantity || 0).toFixed(4)}
                                                        </strong>{" "}
                                                        {symA}

                                                        <small className="trade-log-meta">
                                                            @ ${Number(t.price || 0).toFixed(4)}
                                                        </small>
                                                    </td>

                                                    <td>
                                                        <strong
                                                            className={`trade-pnl ${qtyBClass}`}
                                                        >
                                                            {Number(t.quantity_b || 0) > 0
                                                                ? "+"
                                                                : ""}
                                                            {Number(t.quantity_b || 0).toFixed(4)}
                                                        </strong>{" "}
                                                        {symB}

                                                        <small className="trade-log-meta">
                                                            @ ${Number(t.price_b || 0).toFixed(4)}
                                                        </small>
                                                    </td>
                                                </>
                                            ) : (
                                                <>
                                                    <td>
                                                        ${Number(t.price || 0).toFixed(4)}
                                                    </td>

                                                    <td>
                                                        <strong
                                                            className={`trade-pnl ${qtyAClass}`}
                                                        >
                                                            {Number(t.quantity || 0) > 0
                                                                ? "+"
                                                                : ""}
                                                            {Number(t.quantity || 0).toFixed(4)}
                                                        </strong>
                                                    </td>
                                                </>
                                            )}

                                            <td>
                                                ${Number(t.fees || 0).toFixed(2)}
                                            </td>

                                            <td className={`trade-pnl ${pnlClass}`}>
                                                {isExit ? formatPnl(t.pnl, currency) : "-"}
                                            </td>

                                            <td>
                                                ${Number(t.equity_after || 0).toFixed(2)}
                                            </td>

                                            <td>
                                                {t.position_percentage !== undefined &&
                                                    t.position_percentage > 0 ? (
                                                    <span>
                                                        {Number(
                                                            t.position_percentage
                                                        ).toFixed(1)}
                                                        %
                                                    </span>
                                                ) : (
                                                    <span>0.0%</span>
                                                )}
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>

                        <Pagination
                            currentPage={currentPage}
                            totalPages={totalPages}
                            startIndex={startIndex}
                            endIndex={endIndex}
                            totalItems={totalItems}
                            onPageChange={goToPage}
                            itemLabel="trades"
                        />
                    </>
                )}
            </div>
        </div>
    );
}

export default TradeLogTable;
