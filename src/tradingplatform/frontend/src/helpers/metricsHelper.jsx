
function exitReasonBucket(reason) {
    const value = String(reason ?? "").toLowerCase();
    if (value.includes("stop")) return "stop";
    if (["target", "reversion", "mean"].some((token) => value.includes(token))) return "target";
    if (value.includes("time")) return "time";
    if (["manual", "force", "close", "liquidat", "ruin", "emergency"].some((token) => value.includes(token))) {
        return "force_close";
    }
    return "rule_sell";
}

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
            tip: "Growth of the account over the whole test, as a percentage. Calculated as (ending equity − starting capital) ÷ starting capital × 100, after fees, slippage and spread.",
            value: formatPercentage(totalReturn),
        },
        {
            label: "Total Return ABS",
            tip: "Profit or loss in money over the whole test. Calculated as ending equity − starting capital, after fees, slippage and spread.",
            value: money(totalReturnAbs),
        },
    ];

    if (showBenchmark) {
        metricItems.push(
            {
                label: "Total B&H Return PCT",
                tip: "Buy & hold benchmark: what you would have earned by buying at the first candle and holding until the last. Calculated as (last price − first price) ÷ first price × 100.",
                value: formatPercentage(benchmarkPct),
            },
            {
                label: "Total B&H Return ABS",
                tip: "Buy & hold benchmark in money: the starting capital multiplied by the buy & hold percentage return.",
                value: money(benchmarkAbs),
            },
            {
                label: "Excess Return",
                tip: "How much the strategy beat (positive) or trailed (negative) simply buying and holding. Calculated as strategy return % − buy & hold return %.",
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
            tip: "Largest drop from a peak in equity to a later low, as a percentage of that peak. Calculated as max((peak equity − equity) ÷ peak equity) × 100; the starting capital counts as the first peak.",
            value: formatPercentage(maxDrawdown),
        },
        {
            label: "Profit Factor",
            tip: "How many units of profit for every unit of loss. Calculated as gross profit of winning trades ÷ gross loss of losing trades. Above 1 is profitable; shown as — when there are no losing trades.",
            value: profitFactor === null ? "—" : profitFactor.toFixed(2),
        },
        {
            label: "Sharpe Ratio",
            tip: "Return per unit of volatility. Calculated from the per-candle returns of the equity curve as mean ÷ standard deviation, annualised with √(candles per year) and a risk-free rate of 0. Above 1 is usually considered good.",
            value: sharpeRatio === null ? "—" : sharpeRatio.toFixed(2),
        },
        {
            label: "Win Rate",
            tip: "Share of closed trades that made a profit. Calculated as winning trades ÷ closed trades × 100.",
            value: formatPercentage(winRate),
        },
        {
            label: "Avg Trade Return",
            tip: "Average return of a single closed trade. For each trade: net P&L ÷ equity before the trade × 100, then averaged over all closed trades.",
            value: formatPercentage(avgTradeReturn),
        },
        {
            label: "Average Win",
            tip: "Average profit of a winning trade. Calculated as total net P&L of winning trades ÷ number of winning trades.",
            value: money(avgWin),
        },
        {
            label: "Average Loss",
            tip: "Average loss of a losing trade. Calculated as total net P&L of losing trades ÷ number of losing trades.",
            value:
                avgLoss === null
                    ? "—"
                    : `-${money(Math.abs(avgLoss))}`,
        },
        {
            label: "Risk to Reward",
            tip: "Realised risk-to-reward of the closed trades: how much an average win earns for every unit an average loss costs. Calculated as average win ÷ average loss and shown as 1 : x. Unlike profit factor it ignores how often you win, so read it together with the win rate.",
            value:
                avgWin === null || avgLoss === null || Math.abs(avgLoss) === 0
                    ? "—"
                    : `1 : ${(avgWin / Math.abs(avgLoss)).toFixed(2)}`,
        },
        {
            label: "Time in Market",
            tip: "Share of the test period in which a position was open. Calculated as candles with an open position ÷ total candles × 100.",
            value: formatPercentage(
                metrics.market_exposure_percentage,
                1
            ),
        }
    );

    if (spreadBps !== null) {
        const pairSpread = spreadBpsB !== null && (metrics.spread_details ?? []).length > 1;
        const source = spreadSources.includes("observed")
            ? spreadSources.every((item) => item === "observed") ? "observed" : "observed / settings"
            : "settings";
        metricItems.push({
            label: "Estimated Spread",
            tip: "Assumed bid-ask spread in basis points (1 bps = 0.01%), taken from observed market data or from your settings. Calculated as (ask − bid) ÷ mid price × 10,000; half of it is paid on each fill.",
            value: `${spreadBps.toFixed(2)}${pairSpread ? ` / ${spreadBpsB.toFixed(2)}` : ""} bps (${source})`,
        });
    }

    // Older saved backtests store raw reasons (rule, stop_loss, ruin, ...);
    // group them the same way the backend does (execution/metrics.py).
    const reasons = { rule_sell: 0, target: 0, stop: 0, time: 0, force_close: 0 };
    Object.entries(metrics.exit_reasons ?? {}).forEach(([reason, count]) => {
        reasons[exitReasonBucket(reason)] += number(count);
    });

    const exitReasons = [
        {
            label: "Rule Exits",
            tip: "Number of positions closed because the strategy's own exit or sell rule triggered.",
            value: number(reasons.rule_sell),
        },
        {
            label: "Target Reversions",
            tip: "Number of positions closed because the price (or pair spread) reverted to its target level, e.g. back to the mean.",
            value: number(reasons.target),
        },
        {
            label: "Stop Loss Hits",
            tip: "Number of positions closed because the price reached the stop-loss level.",
            value: number(reasons.stop),
        },
        {
            label: "Time Limit Exits",
            tip: "Number of positions closed because they reached the maximum holding time.",
            value: number(reasons.time),
        },
        {
            label: "System Force Closes",
            tip: "Number of positions closed outside the strategy rules: automatically at the end of the test period or when the equity was used up, or by a manual or emergency close in a trading session.",
            value: number(reasons.force_close),
        },
    ];

    return {
        metricItems,
        exitReasons,
    };
}
