
import React from "react";
import { calculateBacktestMetrics } from "../helpers/metricsHelper";
import CostBreakdown from "./CostBreakdown";
import InfoTip from "./InfoTip";
import "../css/backtest-metrics.css";

function BacktestMetrics({
    metrics,
    trades = [],
    bnhReturnPct = null,
    bnhReturnAbs = null,
    showBenchmark = true,
    isTradingSession = false,
}) {
    if (!metrics) return null;

    const calculatedData = calculateBacktestMetrics(
        metrics,
        trades,
        bnhReturnPct,
        bnhReturnAbs,
        {
            showBenchmark,
            isTradingSession,
        }
    );

    if (!calculatedData) return null;

    const { metricItems, exitReasons } = calculatedData;

    return (
        <div className="metrics-comparison">
            <div className="sf-card backtest-metrics-card">
                <div className="exit-reasons-header">
                    <h4>Performance Breakdown</h4>
                </div>

                <div className="metrics-list metrics-list-2col">
                    {metricItems.map((metric) => (
                        <div key={metric.label} className="metric-row">
                            <span>
                                {metric.label}{" "}
                                {metric.tip && <InfoTip label={`About ${metric.label}`} text={metric.tip} floating />}
                            </span>
                            <strong>{metric.value}</strong>
                        </div>
                    ))}
                </div>
            </div>

            <div className="sf-card backtest-metrics-card">
                <div className="exit-reasons-header">
                    <h4>Exit Reasons Breakdown</h4>
                </div>

                <div className="metrics-list">
                    {exitReasons.map((metric) => (
                        <div key={metric.label} className="metric-row">
                            <span>
                                {metric.label}{" "}
                                {metric.tip && <InfoTip label={`About ${metric.label}`} text={metric.tip} floating />}
                            </span>
                            <strong>{metric.value}</strong>
                        </div>
                    ))}
                </div>
            </div>

            <CostBreakdown summary={metrics.cost_summary} currency={metrics.currency ?? "USD"} />
        </div>
    );
}

export default BacktestMetrics;
