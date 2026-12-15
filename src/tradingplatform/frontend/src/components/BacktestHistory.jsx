import { Fragment, useEffect, useMemo, useState } from "react";
import "./../css/strategy-workspace.css";
import { apiFetch } from "../helpers/auth";
import { currencySign, quoteCurrency } from "./sessions/sessionUtils";
import { FEATURES, LABELS } from "./FeatureLibraryModal";
import { formatRuleSentences } from "./StrategyLogicSummary";

function formatPercent(value) {
    if (value == null || isNaN(value)) return "—";
    return `${Number(value).toFixed(2)}%`;
}

function formatNumber(value) {
    if (value == null || isNaN(value)) return "—";
    return Number(value).toFixed(2);
}

function formatCurrency(value, currency = "USD") {
    if (value == null || isNaN(value)) return "—";
    const prefix = Number(value) > 0 ? "+" : Number(value) < 0 ? "-" : "";
    return `${prefix}${currencySign(currency)}${Math.abs(Number(value)).toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    })}`;
}

// Retrieves data strictly from the flat DB rows
function getHelperMetrics(run, currency) {
    if (!run) return null;
    return {
        totalReturn: formatCurrency(run.total_pnl, currency),
        totalReturnNum: Number(run.total_pnl) || 0,
        maxDrawdown: formatPercent(run.max_drawdown),
        winRate: formatPercent(run.win_rate),
        profitFactor: formatNumber(run.profit_factor),
        sharpeRatio: formatNumber(run.sharpe_ratio),
        tradeCount: run.trade_count ?? 0
    };
}

// Green for a profit, red for a loss (classes in strategy-workspace.css).
function returnTone(value) {
    if (Number(value) > 0) return "metric-positive";
    if (Number(value) < 0) return "metric-negative";
    return "";
}

function formatDay(value) {
    if (!value) return "—";
    return String(value).slice(0, 10);
}

// Train/test split of a run, from the dates it was run with. The workspace
// rounds the split point to a whole day, so the percentage is rounded too.
function getDataSplit(run) {
    const start = new Date(formatDay(run?.train_start_date)).getTime();
    const split = new Date(formatDay(run?.train_end_date)).getTime();
    const end = new Date(formatDay(run?.test_end_date)).getTime();
    if (![start, split, end].every(Number.isFinite) || end <= start || split < start || split > end) {
        return null;
    }
    const train = Math.round(((split - start) / (end - start)) * 100);
    return {
        label: `${train} / ${100 - train}`,
        detail: `Train ${formatDay(run.train_start_date)} – ${formatDay(run.train_end_date)} · Test ${formatDay(run.test_start_date)} – ${formatDay(run.test_end_date)}`,
    };
}

function humanize(name) {
    return String(name).replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

function formatSettingValue(value) {
    if (value === true) return "On";
    if (value === false) return "Off";
    if (value == null || value === "") return "—";
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
}

// Fees, slippage and allocation are stored as fractions (0.0026 = 0.26%).
function formatFraction(value) {
    if (value == null || value === "" || isNaN(value)) return "—";
    return `${Number((Number(value) * 100).toFixed(4))}%`;
}

// The parameters a run was started with, from its strategy snapshot, so the
// run can be recreated after the strategy was edited.
function getRunSettings(run, principle) {
    const snapshot = run?.strategy_snapshot && typeof run.strategy_snapshot === "object"
        ? run.strategy_snapshot
        : null;
    const parameters = snapshot?.parameters && typeof snapshot.parameters === "object"
        ? snapshot.parameters
        : null;

    if (!snapshot || !parameters) return null;

    const featureParams = new Set(Object.values(FEATURES).flatMap(feature => feature.params));

    const features = Object.entries(FEATURES)
        .filter(([key]) => parameters[key] === true)
        .map(([key, feature]) => ({
            key,
            title: feature.title,
            category: feature.category,
            items: feature.params
                .filter(name => name in parameters)
                .map(name => ({ name, label: LABELS[name] || humanize(name), value: parameters[name] }))
        }));

    const other = Object.entries(parameters)
        .filter(([name]) => !name.startsWith("use_") && !featureParams.has(name) && name !== "tokens")
        .map(([name, value]) => ({ name, label: LABELS[name] || humanize(name), value }));

    const rules = principle === "rule_based"
        ? formatRuleSentences(parameters.tokens)
        : [];

    const pair = [run.instrument_symbol, run.instrument2_symbol].filter(Boolean).join(" / ");
    const sizing = snapshot.position_sizing ?? run.position_sizing;

    const general = [
        { label: "Pair", value: pair || "—" },
        { label: "Timeframe", value: run.timeframe || "—" },
        { label: "Training period", value: `${formatDay(run.train_start_date)} – ${formatDay(run.train_end_date)}` },
        { label: "Testing period", value: `${formatDay(run.test_start_date)} – ${formatDay(run.test_end_date)}` },
        { label: "Initial capital", value: formatSettingValue(snapshot.initial_capital ?? run.initial_capital) },
        { label: "Position sizing", value: sizing ? humanize(sizing) : "—" },
        { label: "Position allocation", value: formatFraction(snapshot.position_allocation ?? run.position_allocation) },
        { label: "Maker fee", value: formatFraction(snapshot.maker_fee ?? run.maker_fee) },
        { label: "Taker fee", value: formatFraction(snapshot.taker_fee ?? run.taker_fee) },
        { label: "Slippage", value: formatFraction(snapshot.slippage_rate ?? run.slippage_rate) },
    ];

    return { features, other, rules, general };
}

function RunSettingsDetail({ run, principle }) {
    const settings = getRunSettings(run, principle);

    if (!settings) {
        return (
            <p className="history-inline-message">
                The parameters of this run were not saved.
            </p>
        );
    }

    const { features, other, rules, general } = settings;

    return (
        <div className="run-settings">
            <div className="run-settings-block">
                <h5>Run settings</h5>
                <dl className="run-settings-list">
                    {general.map(item => (
                        <div key={item.label}>
                            <dt>{item.label}</dt>
                            <dd>{item.value}</dd>
                        </div>
                    ))}
                </dl>
            </div>

            {principle === "rule_based" ? (
                <div className="run-settings-block">
                    <h5>Rules</h5>
                    {rules.length > 0 ? (
                        <ol className="run-settings-rules">
                            {rules.map((rule, index) => <li key={index}>{rule}</li>)}
                        </ol>
                    ) : (
                        <p className="run-settings-empty">No rules were defined.</p>
                    )}
                </div>
            ) : (
                <div className="run-settings-block">
                    <h5>Features ({features.length})</h5>
                    {features.length > 0 ? (
                        <div className="run-settings-features">
                            {features.map(feature => (
                                <div key={feature.key} className="run-settings-feature">
                                    <strong>{feature.title}</strong>
                                    {feature.category === "exit" && <span className="sf-pill run-settings-tag">Exit</span>}
                                    {feature.items.length > 0 ? (
                                        <dl className="run-settings-list">
                                            {feature.items.map(item => (
                                                <div key={item.name}>
                                                    <dt>{item.label}</dt>
                                                    <dd>{formatSettingValue(item.value)}</dd>
                                                </div>
                                            ))}
                                        </dl>
                                    ) : (
                                        <p className="run-settings-empty">No parameters.</p>
                                    )}
                                </div>
                            ))}
                        </div>
                    ) : (
                        <p className="run-settings-empty">No features were enabled.</p>
                    )}
                </div>
            )}

            {other.length > 0 && (
                <div className="run-settings-block">
                    <h5>Other parameters</h5>
                    <dl className="run-settings-list">
                        {other.map(item => (
                            <div key={item.name}>
                                <dt>{item.label}</dt>
                                <dd>{formatSettingValue(item.value)}</dd>
                            </div>
                        ))}
                    </dl>
                </div>
            )}
        </div>
    );
}

function getPrincipleLabel(value) {
    const labels = {
        mean_reversion: "Mean Reversion",
        trend_following: "Trend Following",
        pairs_trading: "Pair Trading",
        rule_based: "Rule Based"
    };
    return labels[value] || value || "—";
}

function getStatus(run) {
    const raw = String(run?.status || run?.state || "completed").toLowerCase();
    if (["failed", "error"].includes(raw)) return "Failed";
    if (["running", "pending", "queued"].includes(raw)) return "Running";
    return "Completed";
}

function getRunLabel(run, index) {
    return run?.run_number
        ? `Run ${String(run.run_number).padStart(2, "0")}`
        : `Run ${String(index + 1).padStart(2, "0")}`;
}

function getLatestRun(runs) {
    if (!runs?.length) return null;
    return [...runs].sort((a, b) => {
        const aDate = new Date(a.created_at || 0).getTime();
        const bDate = new Date(b.created_at || 0).getTime();
        return bDate - aDate;
    })[0];
}

function getCurrencyLabel(currency) {
    if (!currency) return null;

    if (currency.symbol) {
        return currency.symbol;
    }

    if (currency.base_asset && currency.quote_asset) {
        return `${currency.base_asset}/${currency.quote_asset}`;
    }

    return currency.base_asset || currency.quote_asset || null;
}

// Currency of the strategy's backtests: the quote currency of its first pair.
function strategyQuote(strategy, currencies) {
    return quoteCurrency(strategy?.crypto1 ?? strategy?.crypto1_id, currencies);
}

function getStrategyCurrencyLabel(strategy, currencies) {
    const currencyMap = new Map(
        currencies.map(currency => [
            String(currency.id),
            getCurrencyLabel(currency)
        ])
    );

    const crypto1Id = strategy.crypto1 ?? strategy.crypto1_id;
    const crypto2Id = strategy.crypto2 ?? strategy.crypto2_id;

    const crypto1 = crypto1Id != null
        ? currencyMap.get(String(crypto1Id))
        : null;

    const crypto2 = crypto2Id != null
        ? currencyMap.get(String(crypto2Id))
        : null;

    if (crypto1 && crypto2) {
        return `${crypto1} / ${crypto2}`;
    }

    if (crypto1) {
        return crypto1;
    }

    if (crypto2) {
        return crypto2;
    }

    return strategy.symbol ||
        strategy.crypto_symbol ||
        strategy.pair ||
        "—";
}

export default function BacktestHistory({
    BASE_URL,
    strategies = [],
    currentStrategyId = null,
    onOpenStrategy,
    onRunBacktest,
    onViewResults
}) {
    const [currencies, setCurrencies] = useState([]);
    const [historyByStrategy, setHistoryByStrategy] = useState({});
    const [loadingByStrategy, setLoadingByStrategy] = useState({});
    const [expandedStrategyId, setExpandedStrategyId] = useState(null);
    const [expandedRunId, setExpandedRunId] = useState(null);
    const [search, setSearch] = useState("");
    const [principleFilter, setPrincipleFilter] = useState("all");
    const [statusFilter, setStatusFilter] = useState("all");
    const [error, setError] = useState("");

    useEffect(() => {
        async function loadCurrencies() {
            try {
                const response = await apiFetch(`${BASE_URL}/currencies`);

                if (!response.ok) {
                    throw new Error("Could not load currencies.");
                }

                const body = await response.json();
                const currencyList = Array.isArray(body)
                    ? body
                    : body?.items || body?.currencies || [];

                setCurrencies(currencyList);
            } catch (err) {
                console.error("Error loading currencies:", err);
            }
        }

        if (BASE_URL) {
            loadCurrencies();
        }
    }, [BASE_URL]);

    async function loadHistory(strategyId, force = false) {
        if (!strategyId) return;
        if (!force && Object.prototype.hasOwnProperty.call(historyByStrategy, strategyId)) return;

        setLoadingByStrategy(previous => ({ ...previous, [strategyId]: true }));
        setError("");

        try {
            const response = await apiFetch(`${BASE_URL}/backtests/history?strategy_id=${encodeURIComponent(strategyId)}`);
            const body = await response.text();
            if (!response.ok) throw new Error(body || `Could not load history for strategy ${strategyId}.`);

            const parsed = body ? JSON.parse(body) : [];
            const runs = Array.isArray(parsed) ? parsed : (parsed?.items || parsed?.runs || []);

            setHistoryByStrategy(previous => ({ ...previous, [strategyId]: runs }));
        } catch (err) {
            setError(err.message || "Could not load backtest history.");
            setHistoryByStrategy(previous => ({ ...previous, [strategyId]: previous[strategyId] || [] }));
        } finally {
            setLoadingByStrategy(previous => ({ ...previous, [strategyId]: false }));
        }
    }

    useEffect(() => {
        if (!strategies.length) return;
        strategies.forEach(strategy => {
            loadHistory(strategy.id);
        });
        // Start on the strategy the user has open, otherwise on the first one.
        const current = currentStrategyId
            ? strategies.find(strategy => String(strategy.id) === String(currentStrategyId))
            : null;
        setExpandedStrategyId(previous => previous == null ? (current ?? strategies[0]).id : previous);
    }, [strategies, currentStrategyId]);

    const filteredStrategies = useMemo(() => {
        return strategies.filter(strategy => {
            const title = String(strategy.title || strategy.name || "").toLowerCase();
            const matchesSearch = title.includes(search.trim().toLowerCase());
            const matchesPrinciple = principleFilter === "all" || strategy.principle === principleFilter;
            const runs = historyByStrategy[strategy.id] || [];
            const hasCompleted = runs.some(run => getStatus(run) === "Completed");
            const matchesStatus = statusFilter === "all" ||
                (statusFilter === "completed" && hasCompleted) ||
                (statusFilter === "not_tested" && runs.length === 0) ||
                (statusFilter === "running" && runs.some(run => getStatus(run) === "Running"));

            return matchesSearch && matchesPrinciple && matchesStatus;
        });
    }, [strategies, historyByStrategy, search, principleFilter, statusFilter]);

    const testedStrategies = strategies.filter(strategy =>
        (historyByStrategy[strategy.id] || []).some(run => getStatus(run) === "Completed")
    ).length;

    function strategyRuns(strategy) {
        return historyByStrategy[strategy.id] || [];
    }

    function strategyLatestRun(strategy) {
        return getLatestRun(strategyRuns(strategy).filter(run => getStatus(run) === "Completed"));
    }

    return (
        <main className="history-page">
            <header className="history-page-heading">
                <div className="history-heading-text">
                    <h3>Strategy &amp; backtest history</h3>
                    <p>Compare saved strategies in a structured table, then drill into the selected strategy’s runs.</p>
                </div>
            </header>

            <section className="history-strategies-section">
                <div className="history-section-title">
                    <h4>Saved strategies ({strategies.length})</h4>
                    <span className="history-section-subtitle">
                        {testedStrategies} with completed backtests {" · "} {strategies.length - testedStrategies} not yet backtested
                    </span>
                </div>

                <div className="history-filters">
                    <label>
                        <span>Search strategies</span>
                        <input type="search" placeholder="Search by strategy name..." value={search} onChange={event => setSearch(event.target.value)} />
                    </label>
                    <label>
                        <span>Principle</span>
                        <select value={principleFilter} onChange={event => setPrincipleFilter(event.target.value)}>
                            <option value="all">All principles</option>
                            {[...new Set(strategies.map(strategy => strategy.principle).filter(Boolean))].map(value => (
                                <option key={value} value={value}>{getPrincipleLabel(value)}</option>
                            ))}
                        </select>
                    </label>
                    <label>
                        <span>Backtest status</span>
                        <select value={statusFilter} onChange={event => setStatusFilter(event.target.value)}>
                            <option value="all">All statuses</option>
                            <option value="completed">Completed backtests</option>
                            <option value="not_tested">Not yet backtested</option>
                            <option value="running">Running</option>
                        </select>
                    </label>
                </div>

                {error && <div className="sf-alert sf-alert--error" role="alert">{error}</div>}

                <div className="sf-table-wrap history-table-wrap">
                    <table className="sf-table history-strategy-table">
                        <thead>
                            <tr>
                                <th>Strategy</th>
                                <th>Principle</th>
                                <th>Last backtest</th>
                                <th>Total return</th>
                                <th>Max drawdown</th>
                                <th>Win rate</th>
                                <th>Profit factor</th>
                                <th>Sharpe ratio</th>
                                <th>Backtest actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {filteredStrategies.map(strategy => {
                                const runs = strategyRuns(strategy);
                                const latest = strategyLatestRun(strategy);
                                const expanded = String(expandedStrategyId) === String(strategy.id);
                                const loading = Boolean(loadingByStrategy[strategy.id]);
                                const latestMetrics = latest ? getHelperMetrics(latest, strategyQuote(strategy, currencies)) : null;
                                const lastCompletedIndex = runs.findIndex(run => String(run.id) === String(latest?.id));

                                return (
                                    <tr key={strategy.id} className={expanded ? "strategy-row expanded" : "strategy-row"}>
                                        <td className="strategy-name-cell">
                                            <div className="strategy-title-text">{strategy.title || strategy.name || `Strategy ${strategy.id}`}</div>
                                            <div className="strategy-subtitle-text">
                                                {getStrategyCurrencyLabel(strategy, currencies)}
                                                {strategy.timeframe ? ` · ${strategy.timeframe}` : ""}
                                            </div>
                                            {expanded && <div className="strategy-selected-label">Selected · history below</div>}
                                            <div className="strategy-row-links">
                                                <button type="button" className="sf-link" onClick={() => onOpenStrategy?.(strategy.id)}>Open strategy</button>
                                                <button type="button" className="sf-link" onClick={() => onOpenStrategy?.(strategy.id)}>Edit</button>
                                            </div>
                                        </td>
                                        <td className="table-text-cell">{getPrincipleLabel(strategy.principle)}</td>
                                        <td className="table-text-cell">
                                            {latest ? (
                                                <>
                                                    <div className="bold-run-text">{getRunLabel(latest, Math.max(lastCompletedIndex, 0))} {" · Latest"}</div>
                                                    <div className="sub-run-text">{getStatus(latest)}</div>
                                                    <div className="sub-run-text">{runs.filter(run => getStatus(run) === "Completed").length} completed runs</div>
                                                </>
                                            ) : loading ? ("Loading...") : (
                                                <div>
                                                    <div className="bold-run-text">Not yet backtested</div>
                                                    <div className="sub-run-text">0 completed runs</div>
                                                </div>
                                            )}
                                        </td>
                                        <td className={`table-text-cell ${latestMetrics ? returnTone(latestMetrics.totalReturnNum) : ""}`}>
                                            {latestMetrics ? latestMetrics.totalReturn : "—"}
                                        </td>
                                        <td className="table-text-cell">{latestMetrics ? latestMetrics.maxDrawdown : "—"}</td>
                                        <td className="table-text-cell">{latestMetrics ? latestMetrics.winRate : "—"}</td>
                                        <td className="table-text-cell">{latestMetrics ? latestMetrics.profitFactor : "—"}</td>
                                        <td className="table-text-cell">{latestMetrics ? latestMetrics.sharpeRatio : "—"}</td>
                                        <td className="history-actions-cell">
                                            <div className="history-action-row">
                                                <button type="button" className="sf-button sf-button--primary sf-button--small" onClick={() => onRunBacktest?.(strategy.id)}>
                                                    {latest ? "Run again" : "Run backtest"}
                                                </button>
                                                {latest && (
                                                    <button type="button" className="sf-link" onClick={() => onViewResults?.(latest.id, strategy.id)}>
                                                        View results
                                                    </button>
                                                )}
                                            </div>
                                            {runs.length > 0 ? (
                                                <button type="button" className="sf-link sf-link--toggle history-expand-button" aria-expanded={expanded} onClick={() => { setExpandedStrategyId(expanded ? null : strategy.id); if (!expanded) loadHistory(strategy.id); }}>
                                                    Past backtests ({runs.length})
                                                </button>
                                            ) : (
                                                <div className="history-no-results">No results available</div>
                                            )}
                                        </td>
                                    </tr>
                                );
                            })}
                            {filteredStrategies.length === 0 && (
                                <tr>
                                    <td colSpan="9" className="history-no-matches">No strategies match these filters.</td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </div>

                {expandedStrategyId != null && (() => {
                    const strategy = strategies.find(item => String(item.id) === String(expandedStrategyId));
                    if (!strategy) return null;

                    const runs = strategyRuns(strategy);
                    const sortedRuns = [...runs].sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));

                    return (
                        <section className="sf-card history-runs-panel">
                            <div className="history-runs-heading">
                                <h2>Previous backtests — {strategy.title || strategy.name}</h2>
                                <p>Selected strategy · {runs.filter(run => getStatus(run) === "Completed").length} completed runs. Click a run to see the parameters it used.</p>
                            </div>
                            {loadingByStrategy[strategy.id] && runs.length === 0 ? (
                                <p className="history-inline-message">Loading previous backtests...</p>
                            ) : runs.length === 0 ? (
                                <p className="history-inline-message">No previous backtests are available for this strategy.</p>
                            ) : (
                                <div className="sf-table-wrap history-runs-table-wrap">
                                    <table className="sf-table history-runs-table">
                                        <thead>
                                            <tr>
                                                <th>Run / status</th>
                                                <th>Timeframe</th>
                                                <th>Start date</th>
                                                <th>Data split (train / test)</th>
                                                <th>Total return</th>
                                                <th>Max drawdown</th>
                                                <th>Win rate</th>
                                                <th>Profit factor</th>
                                                <th>Sharpe ratio</th>
                                                <th>Trades</th>
                                                <th>Result actions</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {sortedRuns.map((run, index) => {
                                                const historicalMetrics = getHelperMetrics(run, strategyQuote(strategy, currencies)) || {};
                                                const split = getDataSplit(run);
                                                const runKey = run.id ?? `${strategy.id}-${index}`;
                                                const runExpanded = String(expandedRunId) === String(runKey);
                                                const toggleRun = () => setExpandedRunId(runExpanded ? null : runKey);
                                                return (
                                                    <Fragment key={runKey}>
                                                    <tr
                                                        className={runExpanded ? "history-run-row expanded" : "history-run-row"}
                                                        tabIndex={0}
                                                        aria-expanded={runExpanded}
                                                        title="Show the parameters of this run"
                                                        onClick={toggleRun}
                                                        onKeyDown={event => {
                                                            if (event.target !== event.currentTarget) return;
                                                            if (event.key === "Enter" || event.key === " ") {
                                                                event.preventDefault();
                                                                toggleRun();
                                                            }
                                                        }}
                                                    >
                                                        <td className="table-text-cell">
                                                            <div className="bold-run-text">
                                                                <span className="history-run-chevron" aria-hidden="true">{runExpanded ? "▾" : "▸"}</span>
                                                                {getRunLabel(run, runs.length - index - 1)} {" · "} {getStatus(run)}
                                                            </div>
                                                            <div className="sub-run-text">{index === 0 ? "Latest" : "Earlier"}</div>
                                                        </td>
                                                        <td className="table-text-cell">{run.timeframe || "—"}</td>
                                                        <td className="table-text-cell">{formatDay(run.train_start_date)}</td>
                                                        <td className="table-text-cell">
                                                            {split ? (
                                                                <>
                                                                    <div className="bold-run-text">{split.label}</div>
                                                                    <div className="sub-run-text">{split.detail}</div>
                                                                </>
                                                            ) : "—"}
                                                        </td>
                                                        <td className={`table-text-cell ${returnTone(historicalMetrics.totalReturnNum)}`}>
                                                            {historicalMetrics.totalReturn ?? "—"}
                                                        </td>
                                                        <td className="table-text-cell">{historicalMetrics.maxDrawdown ?? "—"}</td>
                                                        <td className="table-text-cell">{historicalMetrics.winRate ?? "—"}</td>
                                                        <td className="table-text-cell">{historicalMetrics.profitFactor ?? "—"}</td>
                                                        <td className="table-text-cell">{historicalMetrics.sharpeRatio ?? "—"}</td>
                                                        <td className="table-text-cell">{historicalMetrics.tradeCount ?? "—"}</td>
                                                        <td className="history-run-actions" onClick={event => event.stopPropagation()}>
                                                            <button type="button" className="sf-link sf-link--underline" onClick={() => onViewResults?.(run.id, strategy.id)}>Open results</button>
                                                            <button type="button" className="sf-link sf-link--underline" onClick={() => onRunBacktest?.(strategy.id)}>Rerun</button>
                                                        </td>
                                                    </tr>
                                                    {runExpanded && (
                                                        <tr className="history-run-detail-row">
                                                            <td colSpan="11">
                                                                <RunSettingsDetail run={run} principle={strategy.principle} />
                                                            </td>
                                                        </tr>
                                                    )}
                                                    </Fragment>
                                                );
                                            })}
                                        </tbody>
                                    </table>
                                </div>
                            )}
                        </section>
                    );
                })()}
            </section>
            <footer className="history-page-footer">
                Performance shown is from each strategy’s latest completed run.
            </footer>
        </main>
    );
}