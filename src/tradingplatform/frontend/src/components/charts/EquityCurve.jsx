import { useEffect, useRef, useState } from "react";
import { createChart, LineSeries, AreaSeries, CrosshairMode, createSeriesMarkers } from "lightweight-charts";
import "../../css/charts.css";

function formatDuration(ms) {
  const minutes = Math.round(ms / 60000);
  if (minutes < 60) return `${minutes} min`;
  const hours = minutes / 60;
  if (hours < 24) return `${hours.toFixed(1)} hours`;
  const days = hours / 24;
  return `${days.toFixed(1)} days`;
}

function formatDrawdownPct(value) {
  if (value > 0 && value < 0.01) return "<0.01%";
  return `${value.toFixed(2)}%`;
}

function withOpacity(color, alpha) {
  if (!color) return "rgba(0, 0, 0, 1)";

  if (color.startsWith("#")) {
    let hex = color.slice(1);
    if (hex.length === 3) {
      hex = hex.split("").map((c) => c + c).join("");
    }
    const int = Number.parseInt(hex, 16);
    const r = (int >> 16) & 255;
    const g = (int >> 8) & 255;
    const b = int & 255;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
  if (color.startsWith("rgba(")) {
    const parts = color.slice(5, -1).split(",").map((p) => p.trim());
    return `rgba(${parts[0]}, ${parts[1]}, ${parts[2]}, ${alpha})`;
  }

  return color;
}

function toChartTimestamp(value) {
  if (value == null) return null;

  const numeric = Number(value);

  if (Number.isFinite(numeric)) {
    return Math.floor(
      numeric > 1e12 ? numeric / 1000 : numeric
    );
  }

  const parsed = new Date(value).getTime();

  return Number.isFinite(parsed)
    ? Math.floor(parsed / 1000)
    : null;
}

// seriesLabel / drawdownLabel default to the backtest wording; trading sessions pass their own labels.
function EquityCurve({ data, splitDate, symA, symB, focusedTradeCycle, lineColor = "#A9792E", showBenchmark = true, benchmarkData = [], initialCapital, seriesLabel = "In-Sample", drawdownLabel = "In-Sample DD", }) {
  const eqContainerRef = useRef(null);
  const ddContainerRef = useRef(null);
  const chartRefs = useRef({});

  const [drawdownStats, setDrawdownStats] = useState(null);
  const [showBnh, setShowBnh] = useState(true);

  useEffect(() => {
    if (!eqContainerRef.current || !ddContainerRef.current) return;
    if (!data?.length) return;

    const sanitizeData = (rawData) => {
      const pointsMap = new Map();

      rawData.forEach((item) => {
        const timestamp = item.timestamp ?? item.time;
        const time = toChartTimestamp(timestamp);

        if (time !== null) {
          pointsMap.set(time, {
            ...item,
            timestamp: new Date(time * 1000).toISOString(),
          });
        }
      });

      return Array.from(pointsMap.values())
        .sort(
          (a, b) =>
            toChartTimestamp(a.timestamp) -
            toChartTimestamp(b.timestamp)
        );
    };

    const cleanData = sanitizeData(data);
    const splitTimestamp = splitDate ? (new Date(splitDate).getTime() / 1000) : Infinity;

    const trainData = [];
    const testData = [];
    const bnhData = [];
    const ddTrainData = [];
    const ddTestData = [];

    // Drawdown Calculation Variables
    const rawStartCap = Number(
      initialCapital ??
      cleanData[0]?.equity ??
      10000
    );

    const isPairs = cleanData[0]?.price_a !== undefined;

    const initPriceA = isPairs ? cleanData[0]?.price_a : null;
    const initPriceB = isPairs ? cleanData[0]?.price_b : null;
    const initSinglePrice = !isPairs ? cleanData[0]?.price : null;

    const calcBnH = (point) => {
      if (isPairs && initPriceA && initPriceB) {
        const qtyA = (rawStartCap / 2) / initPriceA;
        const qtyB = (rawStartCap / 2) / initPriceB;

        return (
          qtyA * point.price_a +
          qtyB * point.price_b
        );
      }

      if (!isPairs && initSinglePrice && point.price) {
        return rawStartCap * (point.price / initSinglePrice);
      }

      return rawStartCap;
    };

    const normalizedBenchmark = (benchmarkData ?? [])
      .map((item) => ({
        time: toChartTimestamp(item.timestamp ?? item.time),
        price: Number(item.price ?? item.close ?? item.c),
      }))
      .filter(
        (item) =>
          item.time !== null &&
          Number.isFinite(item.price) &&
          item.price > 0
      )
      .sort((a, b) => a.time - b.time);

    if (
      showBenchmark &&
      normalizedBenchmark.length > 0
    ) {
      const firstBenchmarkPrice = normalizedBenchmark[0].price;

      normalizedBenchmark.forEach((item) => {
        bnhData.push({
          time: item.time,
          value:
            rawStartCap *
            (item.price / firstBenchmarkPrice),
        });
      });
    }

    let maxStitchedEquity = 0;
    let lastTrainPoint = null;

    // Advanced Drawdown Tracking
    // A drawdown period runs from the last peak until equity is back at that
    // peak. Rising or flat equity is never counted as a drawdown.
    let peak = rawStartCap;
    let peakDate = cleanData[0]?.timestamp;
    let inDrawdown = false;
    let maxDd = 0;
    let maxDdDate = null;
    let maxDdPeriodPeak = null;
    let maxDdDuration = 0; // ms
    let recoveryDate = null;

    cleanData.forEach(item => {
      const time = Math.floor(new Date(item.timestamp).getTime() / 1000);
      const equity = Number(item.equity);
      if (!Number.isFinite(time) || !Number.isFinite(equity)) return;

      if (
        showBenchmark &&
        normalizedBenchmark.length === 0
      ) {
        const bnh = calcBnH(item);
        bnhData.push({ time, value: bnh });
      }

      maxStitchedEquity = Math.max(maxStitchedEquity, equity);
      const ddLine = maxStitchedEquity > 0 ? ((equity - maxStitchedEquity) / maxStitchedEquity) * 100 : 0;

      if (time <= splitTimestamp) {
        trainData.push({ time, value: equity });
        ddTrainData.push({ time, value: ddLine });
        lastTrainPoint = { time, equity, dd: ddLine };
      } else {
        if (testData.length === 0 && lastTrainPoint) {
          testData.push({ time: lastTrainPoint.time, value: lastTrainPoint.equity });
          ddTestData.push({ time: lastTrainPoint.time, value: lastTrainPoint.dd });
        }
        testData.push({ time, value: equity });
        ddTestData.push({ time, value: ddLine });
      }

      // Track advanced stats for the summary block
      if (equity >= peak) {
        if (inDrawdown) {
          maxDdDuration = Math.max(maxDdDuration, new Date(item.timestamp) - new Date(peakDate));
          if (maxDdPeriodPeak === peakDate && !recoveryDate) {
            recoveryDate = item.timestamp;
          }
          inDrawdown = false;
        }
        peak = equity;
        peakDate = item.timestamp;
      } else {
        inDrawdown = true;
        const drop = (peak - equity) / peak;
        if (drop > maxDd) {
          maxDd = drop;
          maxDdDate = item.timestamp;
          maxDdPeriodPeak = peakDate;
          recoveryDate = null;
        }
      }
    });

    const lastTimestamp = cleanData[cleanData.length - 1]?.timestamp;
    if (inDrawdown && lastTimestamp) {
      // A drawdown that is still open at the end also counts.
      maxDdDuration = Math.max(maxDdDuration, new Date(lastTimestamp) - new Date(peakDate));
    }

    const currentDd = peak > 0 ? (peak - Number(cleanData[cleanData.length - 1].equity)) / peak : 0;

    setDrawdownStats({
      hasDrawdown: maxDd > 0,
      maxDrawdown: maxDd * 100,
      maxDrawdownDate: maxDdDate,
      longestDurationMs: maxDdDuration,
      recoveryMs: recoveryDate && maxDdDate ? new Date(recoveryDate) - new Date(maxDdDate) : null,
      currentDrawdown: currentDd * 100
    });

    const eqChart = createChart(eqContainerRef.current, {
      width: eqContainerRef.current.clientWidth,
      height: 320,
      layout: { background: { color: "transparent" }, textColor: "#666" },
      grid: { vertLines: { color: "rgba(128,128,128,0.15)" }, horzLines: { color: "rgba(128,128,128,0.15)" } },
      crosshair: { mode: CrosshairMode.Normal },
      // Buy & hold has its own axis (left) so a large move of the coin does
      // not flatten the strategy line on the right axis.
      leftPriceScale: { visible: showBenchmark && showBnh, minimumWidth: 80 },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 0,
        minBarSpacing: 0.01,
        fixLeftEdge: false,
        fixRightEdge: false,
        lockVisibleTimeRangeOnResize: true
      }
    });

    const ddChart = createChart(ddContainerRef.current, {
      width: ddContainerRef.current.clientWidth,
      height: 140,
      layout: { background: { color: "transparent" }, textColor: "#666" },
      grid: { vertLines: { color: "rgba(128,128,128,0.15)" }, horzLines: { color: "rgba(128,128,128,0.15)" } },
      crosshair: { mode: CrosshairMode.Normal },
      // Empty left axis of the same width, so both panes share the time axis.
      leftPriceScale: { visible: showBenchmark && showBnh, minimumWidth: 80, borderVisible: false },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 0,
        minBarSpacing: 0.01,
        fixLeftEdge: false,
        fixRightEdge: false,
        lockVisibleTimeRangeOnResize: true
      }
    });

    const bnhTitle =
      isPairs && symA && symB
        ? `Buy & Hold (50% ${symA} / 50% ${symB})`
        : "Buy & Hold";

    const bnhSeries = showBenchmark && showBnh
      ? eqChart.addSeries(LineSeries, {
        color: "#9ca3af",
        lineWidth: 2,
        lineStyle: 2,
        priceFormat: {
          type: "price",
          precision: 2,
          minMove: 0.01,
        },
        title: bnhTitle,
        priceScaleId: "left",
      })
      : null;

    const trainEqSeries = eqChart.addSeries(LineSeries, {
      color: lineColor, lineWidth: 2, priceFormat: { type: "price", precision: 2, minMove: 0.01 }, title: seriesLabel
    });

    const testEqSeries = eqChart.addSeries(LineSeries, {
      color: "#E85DAF", lineWidth: 2, priceFormat: { type: "price", precision: 2, minMove: 0.01 }, title: "Out-of-Sample"
    });

    const ddTrainSeries = ddChart.addSeries(AreaSeries, {
      topColor: lineColor, bottomColor: withOpacity(lineColor, 0.2), lineColor: lineColor, lineWidth: 2,
      priceFormat: { type: "custom", formatter: price => `${price.toFixed(2)}%` }, title: drawdownLabel
    });

    const ddTestSeries = ddChart.addSeries(AreaSeries, {
      topColor: "rgba(232, 93, 174, 0.46)", bottomColor: "#e85dae28", lineColor: "#E85DAF", lineWidth: 2,
      priceFormat: { type: "custom", formatter: price => `${price.toFixed(2)}%` }, title: "Out-of-Sample DD"
    });

    if (bnhSeries && bnhData.length) {
      bnhSeries.setData(bnhData);
    }
    if (trainData.length) trainEqSeries.setData(trainData);
    if (testData.length) testEqSeries.setData(testData);
    if (ddTrainData.length) ddTrainSeries.setData(ddTrainData);
    if (ddTestData.length) ddTestSeries.setData(ddTestData);

    eqChart.timeScale().fitContent();
    ddChart.timeScale().fitContent();

    const firstTime = cleanData[0]?.time ?? Infinity;
    const lastTime = cleanData[cleanData.length - 1]?.time ?? -Infinity;

    if (Number.isFinite(firstTime) && Number.isFinite(lastTime)) {
      eqChart.timeScale();
      ddChart.timeScale();
    }

    const eqTrainMarkers = createSeriesMarkers(trainEqSeries, []);
    const eqTestMarkers = createSeriesMarkers(testEqSeries, []);
    const ddTrainMarkers = createSeriesMarkers(ddTrainSeries, []);
    const ddTestMarkers = createSeriesMarkers(ddTestSeries, []);

    // Cache the marker instances specifically, not just the series
    chartRefs.current = { eqChart, ddChart, eqTrainMarkers, eqTestMarkers, ddTrainMarkers, ddTestMarkers };

    let isSyncing = false;
    const syncHandler = (sourceChart, targetChart) => (logicalRange) => {
      if (isSyncing || !logicalRange) return;
      isSyncing = true;
      targetChart.timeScale().setVisibleLogicalRange(logicalRange);
      isSyncing = false;
    };

    const eqSub = syncHandler(eqChart, ddChart);
    const ddSub = syncHandler(ddChart, eqChart);

    eqChart.timeScale().subscribeVisibleLogicalRangeChange(eqSub);
    ddChart.timeScale().subscribeVisibleLogicalRangeChange(ddSub);

    const resizeObserver = new ResizeObserver(() => {
      if (eqContainerRef.current) eqChart.applyOptions({ width: eqContainerRef.current.clientWidth });
      if (ddContainerRef.current) ddChart.applyOptions({ width: ddContainerRef.current.clientWidth });
    });

    resizeObserver.observe(eqContainerRef.current);
    resizeObserver.observe(ddContainerRef.current);

    return () => {
      resizeObserver.disconnect();
      eqChart.timeScale().unsubscribeVisibleLogicalRangeChange(eqSub);
      ddChart.timeScale().unsubscribeVisibleLogicalRangeChange(ddSub);
      eqChart.remove();
      ddChart.remove();
      chartRefs.current = {};
    };
  }, [
    data,
    splitDate,
    symA,
    symB,
    benchmarkData,
    initialCapital,
    showBenchmark,
    showBnh,
    lineColor,
    seriesLabel,
    drawdownLabel,
  ]);

  // Handle marker updates to target both the equity curve and drawdown charts simultaneously
  useEffect(() => {
    const { eqChart, eqTrainMarkers, eqTestMarkers, ddTrainMarkers, ddTestMarkers } = chartRefs.current;
    if (!eqChart || !eqTrainMarkers || !eqTestMarkers || !ddTrainMarkers || !ddTestMarkers) return;

    eqTrainMarkers.setMarkers([]);
    eqTestMarkers.setMarkers([]);
    ddTrainMarkers.setMarkers([]);
    ddTestMarkers.setMarkers([]);

    if (!focusedTradeCycle) return;
    const { entry, exit } = focusedTradeCycle;
    const splitTs = splitDate ? (new Date(splitDate).getTime() / 1000) : Infinity;

    const newTrainMarkers = [];
    const newTestMarkers = [];

    const appendMarker = (trade, isEntry) => {
      if (!trade) return;
      const timeNum = Math.floor(new Date(trade.timestamp).getTime() / 1000);
      const targetSeries = timeNum <= splitTs ? newTrainMarkers : newTestMarkers;

      let shape = 'arrowUp';
      let color = '#10b981';
      let position = 'belowBar';
      let text = 'Entry';

      if (isEntry) {
        const isLong = trade.action === 'buy' || trade.action === 'long';
        shape = isLong ? 'arrowUp' : 'arrowDown';
        color = isLong ? '#10b981' : '#ef4444';
        position = isLong ? 'belowBar' : 'aboveBar';
        text = `Entry (${trade.action})`;
      } else {
        shape = 'circle';
        color = trade.pnl >= 0 ? '#10b981' : '#ef4444';
        position = trade.pnl >= 0 ? 'aboveBar' : 'belowBar';
        text = `Exit`;
      }

      targetSeries.push({ time: timeNum, position, color, shape, text, size: 2 });
    };

    appendMarker(entry, true);
    appendMarker(exit, false);

    newTrainMarkers.sort((a, b) => a.time - b.time);
    newTestMarkers.sort((a, b) => a.time - b.time);

    // Apply markers to both chart panes
    eqTrainMarkers.setMarkers(newTrainMarkers);
    eqTestMarkers.setMarkers(newTestMarkers);
    ddTrainMarkers.setMarkers(newTrainMarkers);
    ddTestMarkers.setMarkers(newTestMarkers);

  }, [focusedTradeCycle, splitDate, data, showBnh]);

  return (
    <div className="equity-curve-wrapper">
      <div className="chart-control-row chart-control-right">
        {showBenchmark && (
          <div className="toggle-container">
            <label className="toggle-switch">
              <input type="checkbox" checked={showBnh} onChange={(event) => setShowBnh(event.target.checked)} />
              <span className="toggle-slider"></span>
            </label>
            <span className="toggle-label-text">Buy &amp; Hold {showBnh ? "(On)" : "(Off)"}</span>
          </div>
        )}
      </div>
      <div ref={eqContainerRef} className="equity-chart-pane" />
      <h4 className="drawdown-title">Drawdown Depth</h4>
      <div ref={ddContainerRef} className="drawdown-chart-pane" />

      {drawdownStats && (
        <div className="drawdown-summary">
          <div className="drawdown-summary-item">
            <span className="sf-label drawdown-summary-label">Max Drawdown</span>
            <strong className="drawdown-summary-value sf-value--negative">
              -{formatDrawdownPct(drawdownStats.maxDrawdown)}
              {drawdownStats.maxDrawdownDate && ` on ${new Date(drawdownStats.maxDrawdownDate).toLocaleDateString()}`}
            </strong>
          </div>
          <div className="drawdown-summary-item">
            <span className="sf-label drawdown-summary-label">Longest Duration</span>
            <strong className="drawdown-summary-value">
              {drawdownStats.hasDrawdown ? formatDuration(drawdownStats.longestDurationMs) : "—"}
            </strong>
          </div>
          <div className="drawdown-summary-item">
            <span className="sf-label drawdown-summary-label">Recovery Duration</span>
            <strong className="drawdown-summary-value sf-text-muted">
              {!drawdownStats.hasDrawdown
                ? "No drawdown"
                : drawdownStats.recoveryMs != null
                  ? `${formatDuration(drawdownStats.recoveryMs)} from trough to peak`
                  : "Not recovered yet"}
            </strong>
          </div>
          <div className="drawdown-summary-item">
            <span className="sf-label drawdown-summary-label">Current Drawdown</span>
            <strong className="drawdown-summary-value">-{formatDrawdownPct(drawdownStats.currentDrawdown)}</strong>
          </div>
        </div>
      )}
    </div>
  );
}

export default EquityCurve;