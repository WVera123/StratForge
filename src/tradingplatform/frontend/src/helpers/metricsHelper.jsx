
export function calculateBacktestMetrics(
    metrics,
    trades = [],
    bnhReturnPct = null,
    bnhReturnAbs = null,
    options = {}
) {
    if (!metrics) return null;

    const {
        showBenchmark = true,
        isTradingSession = false,
    } = options;

    const number = (value, fallback = 0) => {
        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed : fallback;
    };

    const optionalNumber = (value) => {
        if (value === null || value === undefined || value === "") {
            return null;
        }

        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed : null;
    };

    const formatPercentage = (value, decimals = 2) => {
        const parsed = optionalNumber(value);
        return parsed === null ? "—" : `${parsed.toFixed(decimals)}%`;
    };

    const totalReturnAbs = optionalNumber(
        metrics.total_return_abs ??
        metrics.total_net_profit ??
        metrics.total_return ??
        metrics.net_realized_pnl
    );

    const totalReturn = optionalNumber(
        metrics.total_return_percentage ?? metrics.total_return_pct
    );

    const benchmarkPct = optionalNumber(bnhReturnPct);
    const benchmarkAbs = optionalNumber(bnhReturnAbs);

    const maxDrawdown = optionalNumber(
        metrics.max_drawdown_percentage ?? metrics.max_drawdown
    );

    const winRate = optionalNumber(metrics.win_rate);
    const currency = metrics.currency ?? "USD";

    const money = (value) => {
        const parsed = optionalNumber(value);

        if (parsed === null) return "—";

        return new Intl.NumberFormat(undefined, {
            style: "currency",
            currency,
            maximumFractionDigits: 2,
        }).format(parsed);
    };

    let avgWin;
    let avgLoss;
    let avgTradeReturn;

    if (isTradingSession) {
        // Trading session analytics are calculated by the backend.
        avgWin = optionalNumber(metrics.avg_win);
        avgLoss = optionalNumber(metrics.avg_loss);
        avgTradeReturn = optionalNumber(
            metrics.avg_trade_return_percentage
        );
    } else {
        // Preserve the existing backtesting fallback calculations.
        const exitTrades = trades.filter((trade) =>
            ["sell", "exit"].includes(
                String(trade.action ?? "").toLowerCase()
            )
        );

        const wins = exitTrades.filter((trade) =>
            number(trade.net_pnl ?? trade.pnl) > 0
        );

        const losses = exitTrades.filter((trade) =>
            number(trade.net_pnl ?? trade.pnl) < 0
        );

        const pnlOf = (trade) =>
            number(trade.net_pnl ?? trade.pnl);

        const computedAvgWin = wins.length
            ? wins.reduce((sum, trade) => sum + pnlOf(trade), 0) / wins.length
            : null;

        const computedAvgLoss = losses.length
            ? Math.abs(
                losses.reduce((sum, trade) => sum + pnlOf(trade), 0) /
                losses.length
            )
            : null;

        const returns = exitTrades
            .map((trade) => {
                const pnl = pnlOf(trade);
                const equityBefore = number(trade.equity_after) - pnl;

                return equityBefore > 0
                    ? (pnl / equityBefore) * 100
                    : null;
            })
            .filter((value) => value !== null);

        const computedAvgTradeReturn = returns.length
            ? returns.reduce((sum, value) => sum + value, 0) / returns.length
            : null;

        avgWin = optionalNumber(metrics.avg_win) ?? computedAvgWin;
        avgLoss = optionalNumber(metrics.avg_loss) ?? computedAvgLoss;
        avgTradeReturn =
            optionalNumber(metrics.avg_trade_return_percentage) ??
            computedAvgTradeReturn;
    }

    const profitFactor = optionalNumber(metrics.profit_factor);
    const sharpeRatio = optionalNumber(metrics.sharpe_ratio);

    const totalFees = optionalNumber(metrics.total_fees);
    // Trading sessions report total_slippage, backtests total_slippage_cost.
    const totalSlippage = optionalNumber(metrics.total_slippage ?? metrics.total_slippage_cost);
    const totalSpread = optionalNumber(metrics.total_spread_cost);
    const spreadBps = optionalNumber(metrics.spread_bps);
    const spreadBpsB = optionalNumber(metrics.spread_bps_b);
    const spreadSources = (metrics.spread_details ?? []).map((item) => item.source);

    const metricItems = [
        {
            label: "Total Return PCT",
            value: formatPercentage(totalReturn),
        },
        {
            label: "Total Return ABS",
            value: money(totalReturnAbs),
        },
    ];

    if (showBenchmark) {
        metricItems.push(
            {
                label: "Total B&H Return PCT",
                value: formatPercentage(benchmarkPct),
            },
            {
                label: "Total B&H Return ABS",
                value: money(benchmarkAbs),
            },
            {
                label: "Excess Return",
                value:
                    totalReturn === null || benchmarkPct === null
                        ? "—"
                        : formatPercentage(totalReturn - benchmarkPct),
            }
        );
    }

    metricItems.push(
        {
            label: "Max Drawdown",
            value: formatPercentage(maxDrawdown),
        },
        {
            label: "Profit Factor",
            value: profitFactor === null ? "—" : profitFactor.toFixed(2),
        },
        {
            label: "Sharpe Ratio",
            value: sharpeRatio === null ? "—" : sharpeRatio.toFixed(2),
        },
        {
            label: "Win Rate",
            value: formatPercentage(winRate),
        },
        {
            label: "Avg Trade Return",
            value: formatPercentage(avgTradeReturn),
        },
        {
            label: "Average Win",
            value: money(avgWin),
        },
        {
            label: "Average Loss",
            value:
                avgLoss === null
                    ? "—"
                    : `-${money(Math.abs(avgLoss))}`,
        },
        {
            label: "Time in Market",
            value: formatPercentage(
                metrics.market_exposure_percentage,
                1
            ),
        },
        {
            label: totalSpread === null ? "Fee & Slippage Drag" : "Fee, Slippage & Spread Drag",
            value:
                totalFees === null && totalSlippage === null && totalSpread === null
                    ? "—"
                    : `-${money(
                        Math.abs(number(totalFees) + number(totalSlippage) + number(totalSpread))
                    )}`,
        }
    );

    if (spreadBps !== null) {
        const pairSpread = spreadBpsB !== null && (metrics.spread_details ?? []).length > 1;
        const source = spreadSources.includes("observed")
            ? spreadSources.every((item) => item === "observed") ? "observed" : "observed / settings"
            : "settings";
        metricItems.push({
            label: "Estimated Spread",
            value: `${spreadBps.toFixed(2)}${pairSpread ? ` / ${spreadBpsB.toFixed(2)}` : ""} bps (${source})`,
        });
    }

    const reasons = metrics.exit_reasons ?? {};

    const exitReasons = [
        {
            label: "Rule Exits",
            value: number(reasons.rule_sell),
        },
        {
            label: "Target Reversions",
            value: number(reasons.target),
        },
        {
            label: "Stop Loss Hits",
            value: number(reasons.stop),
        },
        {
            label: "Time Limit Exits",
            value: number(reasons.time),
        },
        {
            label: "System Force Closes",
            value: number(reasons.force_close),
        },
    ];

    return {
        metricItems,
        exitReasons,
    };
}
