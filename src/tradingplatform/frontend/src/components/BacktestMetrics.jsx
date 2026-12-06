
import React from "react";
import { calculateBacktestMetrics } from "../helpers/MetricsHelper";

function BacktestMetrics({
    metrics,
    trades = [],
    bnhReturnPct = null,
    bnhReturnAbs = null,
    showBenchmark = true,
    isPaperTrading = false,
}) {
    if (!metrics) return null;

    const calculatedData = calculateBacktestMetrics(
        metrics,
        trades,
        bnhReturnPct,
        bnhReturnAbs,
        {
            showBenchmark,
            isPaperTrading,
        }
    );

    if (!calculatedData) return null;

    const { metricItems, exitReasons } = calculatedData;

    return (
        <div className="metrics-comparison">
            <div className="backtest-metrics-card">
                <div className="exit-reasons-header">
                    <h4>Performance Breakdown</h4>
                </div>

                <div className="metrics-list metrics-list-2col">
                    {metricItems.map((metric) => (
                        <div key={metric.label} className="metric-row">
                            <span>{metric.label}</span>
                            <strong>{metric.value}</strong>
                        </div>
                    ))}
                </div>
            </div>

            <div className="backtest-metrics-card">
                <div className="exit-reasons-header">
                    <h4>Exit Reasons Breakdown</h4>
                </div>

                <div className="metrics-list">
                    {exitReasons.map((metric) => (
                        <div key={metric.label} className="metric-row">
                            <span>{metric.label}</span>
                            <strong>{metric.value}</strong>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}

export default BacktestMetrics;
