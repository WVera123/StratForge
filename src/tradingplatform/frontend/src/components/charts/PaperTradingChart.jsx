
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  createSeriesMarkers,
} from "lightweight-charts";

function normalizeTimestamp(value) {
  if (typeof value === "number") {
    return Math.floor(value > 1e12 ? value / 1000 : value);
  }

  if (!value) return null;

  const parsed = new Date(value).getTime();

  return Number.isFinite(parsed)
    ? Math.floor(parsed / 1000)
    : null;
}

function isValidNumber(value) {
  return (
    value !== null &&
    value !== undefined &&
    value !== "" &&
    Number.isFinite(Number(value))
  );
}

function normalizeData(data) {
  if (!Array.isArray(data)) return [];

  const normalized = data
    .map((item) => {
      const time = normalizeTimestamp(item.timestamp ?? item.time);

      if (time === null) return null;

      return { ...item, time };
    })
    .filter(Boolean)
    .sort((a, b) => a.time - b.time);

  return normalized.filter(
    (item, index) =>
      index === 0 || item.time !== normalized[index - 1].time
  );
}

function getLineData(data, field) {
  return data
    .filter((item) => isValidNumber(item[field]))
    .map((item) => ({
      time: item.time,
      value: Number(item[field]),
    }));
}

function getCandlestickData(data) {
  return data
    .filter(
      (item) =>
        isValidNumber(item.open) &&
        isValidNumber(item.high) &&
        isValidNumber(item.low) &&
        isValidNumber(item.close)
    )
    .map((item) => ({
      time: item.time,
      open: Number(item.open),
      high: Number(item.high),
      low: Number(item.low),
      close: Number(item.close),
    }));
}

function getMarkers(data) {
  return data
    .map((item) => {
      const time = item.time ?? normalizeTimestamp(item.timestamp);
      const signal = String(item.signal ?? "").toLowerCase();

      if (time === null || !signal || signal === "hold") return null;

      if (signal === "long" || signal === "buy") {
        return {
          time,
          position: "belowBar",
          color: "#16a34a",
          shape: "arrowUp",
          text: "Long",
        };
      }

      if (signal === "short" || signal === "sell") {
        return {
          time,
          position: "aboveBar",
          color: "#dc2626",
          shape: "arrowDown",
          text: "Short",
        };
      }

      if (signal.startsWith("exit")) {
        return {
          time,
          position: "aboveBar",
          color: "#6b7280",
          shape: "circle",
          text: "Exit",
        };
      }

      return null;
    })
    .filter(Boolean)
    .sort((a, b) => a.time - b.time)
    .filter(
      (marker, index, array) =>
        index === 0 || marker.time !== array[index - 1].time
    );
}

function normalizeExternalMarkers(markers) {
  if (!Array.isArray(markers)) return [];

  return markers
    .map((marker) => {
      const time = normalizeTimestamp(marker.time ?? marker.timestamp);

      if (time === null) return null;

      return {
        ...marker,
        time,
      };
    })
    .filter(Boolean)
    .sort((a, b) => a.time - b.time);
}

const FOCUS_SPAN_CANDLES = 30;

const TIMEFRAME_SECONDS = {
  "1m": 60,
  "1h": 3600,
  "1d": 86400,
};

function resizeChart(chart, container) {
  if (!chart || !container) return;

  const width = container.clientWidth;

  if (width > 0) {
    chart.applyOptions({ width });
  }
}

function detectIndicators(data) {
  const has = (field) =>
    data.some((item) => isValidNumber(item[field]));

  return {
    dualMA: has("short_ma") || has("long_ma"),

    tripleMA:
      has("triple_ma_fast") ||
      has("triple_ma_medium") ||
      has("triple_ma_slow"),

    trendSMA: has("trend_sma"),
    maExit: has("ma_exit_line"),
    vwap: has("vwap"),

    bollinger: has("bb_upper") && has("bb_lower"),
    donchian: has("donchian_upper") && has("donchian_lower"),
    atr: has("atr_upper") && has("atr_lower"),

    rsi: has("rsi"),
    zscore: has("z_score"),
    macd: has("macd"),
    adx: has("adx"),

    pairs: has("normalized_a") && has("normalized_b"),
    correlation: has("rolling_correlation"),
  };
}

const COMMON_OPTIONS = {
  layout: {
    textColor: "#374151",
    background: { color: "#ffffff" },
    fontFamily: "Manrope, sans-serif",
  },
  grid: {
    vertLines: { color: "#e5e7eb" },
    horzLines: { color: "#e5e7eb" },
  },
  crosshair: { mode: 1 },
  timeScale: {
    timeVisible: true,
    secondsVisible: false,
    rightOffset: 0,
    minBarSpacing: 0.01,
    fixLeftEdge: false,
    fixRightEdge: false,
    lockVisibleTimeRangeOnResize: true,
  },
};

class ChannelBandRenderer {
  constructor(view, fillColor) {
    this.view = view;
    this.fillColor = fillColor;
  }

  draw(target) {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const chart = this.view.chart;
      const series = this.view.series;
      const data = this.view.data;

      if (!chart || !series || !data || data.length < 2) return;

      const timeScale = chart.timeScale();
      const points = [];

      data.forEach((item) => {
        const x = timeScale.timeToCoordinate(item.time);
        const upper = series.priceToCoordinate(item.upper);
        const lower = series.priceToCoordinate(item.lower);

        if (x === null || upper === null || lower === null) return;

        points.push({
          x: x * scope.horizontalPixelRatio,
          upper: upper * scope.verticalPixelRatio,
          lower: lower * scope.verticalPixelRatio,
        });
      });

      if (points.length < 2) return;

      ctx.beginPath();
      ctx.moveTo(points[0].x, points[0].upper);

      for (let i = 1; i < points.length; i++) {
        ctx.lineTo(points[i].x, points[i].upper);
      }

      for (let i = points.length - 1; i >= 0; i--) {
        ctx.lineTo(points[i].x, points[i].lower);
      }

      ctx.closePath();
      ctx.fillStyle = this.fillColor;
      ctx.fill();
    });
  }
}

class ChannelBandPaneView {
  constructor(chart, series, data, fillColor) {
    this.chart = chart;
    this.series = series;
    this.data = data;
    this.rendererInstance = new ChannelBandRenderer(this, fillColor);
  }

  renderer() {
    return this.rendererInstance;
  }
}

class ChannelBandPrimitive {
  constructor(chart, series, data, fillColor) {
    this.chart = chart;
    this.series = series;
    this.paneView = new ChannelBandPaneView(
      chart,
      series,
      data,
      fillColor
    );
  }

  paneViews() {
    return [this.paneView];
  }

  attached({ requestUpdate }) {
    this.requestUpdate = requestUpdate;
  }

  detached() {
    this.requestUpdate = undefined;
  }

  updateAllViews() {
    this.requestUpdate?.();
  }
}

export default function PaperTradingChart({
  candles = [],
  markers = [],
  symbol = "—",
  secondSymbol = "Asset B",
  timeframe = "—",
  isLive = false,
  loading = false,
  error = "",
  parameters = {},
  focusedOrder = null,
  onClearFocus,
}) {
  // focusedOrder: { id, timestamp, side, label } of an order clicked in the
  // Orders table. Its candle is highlighted and the chart zooms in on it.
  const cardRef = useRef(null);
  const priceContainerRef = useRef(null);
  const rsiContainerRef = useRef(null);
  const zscoreContainerRef = useRef(null);
  const macdContainerRef = useRef(null);
  const adxContainerRef = useRef(null);
  const pairsContainerRef = useRef(null);
  const correlationContainerRef = useRef(null);

  const priceChartRef = useRef(null);
  const candleSeriesRef = useRef(null);
  const signalMarkersRef = useRef(null);

  const indicatorSeriesRef = useRef({});
  const channelPrimitivesRef = useRef({});

  const secondaryChartsRef = useRef({});
  const secondarySeriesRef = useRef({});

  // Used to decide when the main chart needs a new fitContent().
  const lastFittedTimeframeRef = useRef(null);
  const hasFittedContentRef = useRef(false);

  const [chartError, setChartError] = useState("");
  const [hasValidCandles, setHasValidCandles] = useState(false);
  const [showSignals, setShowSignals] = useState(true);

  const normalizedData = useMemo(
    () => normalizeData(candles),
    [candles]
  );

  const candleData = useMemo(
    () => getCandlestickData(normalizedData),
    [normalizedData]
  );

  const indicators = useMemo(
    () => detectIndicators(normalizedData),
    [normalizedData]
  );

  const normalizedMarkers = useMemo(() => {
    return markers.length
      ? normalizeExternalMarkers(markers)
      : getMarkers(normalizedData);
  }, [markers, normalizedData]);

  const focusMarker = useMemo(() => {
    if (!focusedOrder || candleData.length === 0) return null;

    const orderTime = normalizeTimestamp(focusedOrder.timestamp);
    if (orderTime === null) return null;

    // The order fills at the open of a candle; snap to that candle.
    let candleTime = null;
    for (const candle of candleData) {
      if (candle.time <= orderTime) {
        candleTime = candle.time;
      } else {
        break;
      }
    }

    if (candleTime === null) return null;

    const isBuy = String(focusedOrder.side).toLowerCase() === "buy";

    return {
      time: candleTime,
      position: isBuy ? "belowBar" : "aboveBar",
      color: "#5D5FEF",
      shape: isBuy ? "arrowUp" : "arrowDown",
      text: focusedOrder.label ?? "Selected order",
      size: 2,
    };
  }, [focusedOrder, candleData]);

  const parameterSignature = useMemo(
    () => JSON.stringify(parameters ?? {}),
    [parameters]
  );

  useEffect(() => {
    setHasValidCandles(candleData.length > 0);
  }, [candleData]);

  useEffect(() => {
    if (!hasValidCandles || !priceContainerRef.current) {
      return undefined;
    }

    let chart;
    let observer;

    try {
      chart = createChart(priceContainerRef.current, {
        ...COMMON_OPTIONS,
        width: priceContainerRef.current.clientWidth,
        height: 450,
      });

      const candleSeries = chart.addSeries(CandlestickSeries, {
        upColor: "#16a34a",
        downColor: "#dc2626",
        borderUpColor: "#16a34a",
        borderDownColor: "#dc2626",
        wickUpColor: "#16a34a",
        wickDownColor: "#dc2626",
      });

      signalMarkersRef.current = createSeriesMarkers(candleSeries, []);

      priceChartRef.current = chart;
      candleSeriesRef.current = candleSeries;

      observer = new ResizeObserver(() => {
        resizeChart(chart, priceContainerRef.current);
      });

      observer.observe(priceContainerRef.current);

      setChartError("");
    } catch (err) {
      console.error("Unable to initialise price chart:", err);
      setChartError(err?.message || "Unable to initialise chart.");
    }

    return () => {
      observer?.disconnect();
      chart?.remove();

      priceChartRef.current = null;
      candleSeriesRef.current = null;
      signalMarkersRef.current = null;

      indicatorSeriesRef.current = {};
      channelPrimitivesRef.current = {};

      hasFittedContentRef.current = false;
    };
  }, [
    hasValidCandles
  ]);

  useEffect(() => {
    if (!hasValidCandles) return undefined;

    const definitions = [
      {
        key: "rsi",
        enabled: indicators.rsi,
        container: rsiContainerRef.current,
        height: 150,
      },
      {
        key: "zscore",
        enabled: indicators.zscore,
        container: zscoreContainerRef.current,
        height: 150,
      },
      {
        key: "macd",
        enabled: indicators.macd,
        container: macdContainerRef.current,
        height: 150,
      },
      {
        key: "adx",
        enabled: indicators.adx,
        container: adxContainerRef.current,
        height: 150,
      },
      {
        key: "pairs",
        enabled: indicators.pairs,
        container: pairsContainerRef.current,
        height: 300,
      },
      {
        key: "correlation",
        enabled: indicators.correlation,
        container: correlationContainerRef.current,
        height: 150,
      },
    ];

    const charts = {};
    const series = {};
    const observers = [];
    const subscriptions = [];

    const addLine = (chart, key, options) => {
      series[key] = chart.addSeries(LineSeries, options);
    };

    try {
      definitions.forEach((definition) => {
        if (!definition.enabled || !definition.container) return;

        const chart = createChart(definition.container, {
          ...COMMON_OPTIONS,
          width: definition.container.clientWidth,
          height: definition.height,
        });

        charts[definition.key] = chart;

        const observer = new ResizeObserver(() => {
          resizeChart(chart, definition.container);
        });

        observer.observe(definition.container);
        observers.push(observer);

        /* RSI */
        if (definition.key === "rsi") {
          addLine(chart, "rsi", {
            color: "#000000",
            lineWidth: 2,
            title: "RSI",
          });

          series.rsi.createPriceLine({
            price: 50,
            color: "#9ca3af",
            lineWidth: 1,
            lineStyle: 2,
            axisLabelVisible: false,
            title: "",
          });

          if (isValidNumber(parameters.rsi_overbought)) {
            series.rsi.createPriceLine({
              price: Number(parameters.rsi_overbought),
              color: "#dc2626",
              lineWidth: 1,
              lineStyle: 2,
              title: "Overbought",
            });
          }

          if (isValidNumber(parameters.rsi_oversold)) {
            series.rsi.createPriceLine({
              price: Number(parameters.rsi_oversold),
              color: "#16a34a",
              lineWidth: 1,
              lineStyle: 2,
              title: "Oversold",
            });
          }
        }

        /* Z-Score */
        if (definition.key === "zscore") {
          addLine(chart, "zscore", {
            color: "#000000",
            lineWidth: 2,
            title: "Z-Score",
          });

          if (isValidNumber(parameters.zscore_long_entry)) {
            series.zscore.createPriceLine({
              price: Number(parameters.zscore_long_entry),
              color: "#16a34a",
              lineWidth: 1,
              lineStyle: 2,
              title: "Long entry",
            });
          }

          if (isValidNumber(parameters.zscore_short_entry)) {
            series.zscore.createPriceLine({
              price: Number(parameters.zscore_short_entry),
              color: "#dc2626",
              lineWidth: 1,
              lineStyle: 2,
              title: "Short entry",
            });
          }

          if (isValidNumber(parameters.zscore_exit)) {
            series.zscore.createPriceLine({
              price: Number(parameters.zscore_exit),
              color: "#6b7280",
              lineWidth: 1,
              lineStyle: 2,
              title: "Exit",
            });
          }

          if (
            parameters.use_stop_loss &&
            isValidNumber(parameters.zscore_stop_loss)
          ) {
            const stop = Math.abs(Number(parameters.zscore_stop_loss));

            series.zscore.createPriceLine({
              price: stop,
              color: "#991b1b",
              lineWidth: 1,
              lineStyle: 3,
              title: "Stop Short",
            });

            series.zscore.createPriceLine({
              price: -stop,
              color: "#991b1b",
              lineWidth: 1,
              lineStyle: 3,
              title: "Stop Long",
            });
          }
        }

        /* MACD */
        if (definition.key === "macd") {
          series.macdHistogram = chart.addSeries(HistogramSeries, {
            priceFormat: {
              type: "price",
              precision: 4,
              minMove: 0.0001,
            },
          });

          addLine(chart, "macd", {
            color: "#000000",
            lineWidth: 2,
            title: "MACD",
          });

          addLine(chart, "macdSignal", {
            color: "#dc2626",
            lineWidth: 1,
            title: "Signal",
          });

          series.macd.createPriceLine({
            price: 0,
            color: "#6b7280",
            lineWidth: 1,
            lineStyle: 2,
            title: "Zero",
          });
        }

        /* ADX */
        if (definition.key === "adx") {
          addLine(chart, "adx", {
            color: "#000000",
            lineWidth: 2,
            title: "ADX",
          });

          addLine(chart, "plusDi", {
            color: "#16a34a",
            lineWidth: 1,
            title: "+DI",
          });

          addLine(chart, "minusDi", {
            color: "#dc2626",
            lineWidth: 1,
            title: "-DI",
          });

          if (isValidNumber(parameters.adx_threshold)) {
            series.adx.createPriceLine({
              price: Number(parameters.adx_threshold),
              color: "#6b7280",
              lineWidth: 1,
              lineStyle: 2,
              title: "Threshold",
            });
          }
        }

        /* Pairs trading */
        if (definition.key === "pairs") {
          addLine(chart, "normalizedA", {
            color: "#2563eb",
            lineWidth: 2,
            title: `${symbol} (Log)`,
          });

          addLine(chart, "normalizedB", {
            color: "#f59e0b",
            lineWidth: 2,
            title: `${secondSymbol} (Beta-Adjusted Log)`,
          });
        }

        /* Rolling correlation */
        if (definition.key === "correlation") {
          addLine(chart, "correlation", {
            color: "#000000",
            lineWidth: 2,
            title: "Rolling Correlation",
          });

          if (isValidNumber(parameters.correlation_threshold)) {
            series.correlation.createPriceLine({
              price: Number(parameters.correlation_threshold),
              color: "#6b7280",
              lineWidth: 1,
              lineStyle: 2,
              title: "Min Threshold",
            });
          }
        }
      });
    } catch (err) {
      console.error("Unable to initialise indicator charts:", err);
      setChartError(err?.message || "Unable to initialise indicator charts.");
    }

    secondaryChartsRef.current = charts;
    secondarySeriesRef.current = series;

    /* Synchronise visible time ranges across all charts. */
    const allCharts = [
      priceChartRef.current,
      ...Object.values(charts),
    ].filter(Boolean);

    let isSyncing = false;

    allCharts.forEach((sourceChart) => {
      const handler = (logicalRange) => {
        if (isSyncing || !logicalRange) return;

        isSyncing = true;

        try {
          allCharts.forEach((targetChart) => {
            if (targetChart === sourceChart) return;

            try {
              targetChart.timeScale().setVisibleLogicalRange(logicalRange);
            } catch {
              // The target chart may not have data yet.
            }
          });
        } finally {
          isSyncing = false;
        }
      };

      sourceChart.timeScale().subscribeVisibleLogicalRangeChange(handler);
      subscriptions.push({ chart: sourceChart, handler });
    });

    return () => {
      observers.forEach((observer) => observer.disconnect());

      subscriptions.forEach(({ chart, handler }) => {
        chart.timeScale().unsubscribeVisibleLogicalRangeChange(handler);
      });

      Object.values(charts).forEach((chart) => chart.remove());

      secondaryChartsRef.current = {};
      secondarySeriesRef.current = {};
    };
  }, [
    hasValidCandles,
    indicators.rsi,
    indicators.zscore,
    indicators.macd,
    indicators.adx,
    indicators.pairs,
    indicators.correlation,
    parameterSignature,
    symbol,
    secondSymbol,
  ]);

  useEffect(() => {
    const chart = priceChartRef.current;
    const candleSeries = candleSeriesRef.current;

    if (!hasValidCandles || !chart || !candleSeries) return;

    try {
      candleSeries.setData(candleData);

      setChartError("");

      const addOrUpdateLine = (key, field, options) => {
        const data = getLineData(normalizedData, field);
        let series = indicatorSeriesRef.current[key];

        if (!data.length) {
          if (series) {
            chart.removeSeries(series);
            delete indicatorSeriesRef.current[key];
          }
          return;
        }

        if (!series) {
          series = chart.addSeries(LineSeries, {
            priceLineVisible: false,
            lastValueVisible: true,
            crosshairMarkerVisible: true,
            ...options,
          });

          indicatorSeriesRef.current[key] = series;
        }

        series.setData(data);
      };

      /* Moving averages */

      // Dual MA
      addOrUpdateLine("short_ma", "short_ma", {
        color: "#22c55e",
        lineWidth: 1,
        title: "Fast MA",
      });

      addOrUpdateLine("long_ma", "long_ma", {
        color: "#ef4444",
        lineWidth: 2,
        title: "Slow MA",
      });

      // Triple MA
      addOrUpdateLine("triple_ma_fast", "triple_ma_fast", {
        color: "#22c55e",
        lineWidth: 1,
        title: "Fast Triple",
      });

      addOrUpdateLine("triple_ma_medium", "triple_ma_medium", {
        color: "#eab308",
        lineWidth: 1,
        title: "Med Triple",
      });

      addOrUpdateLine("triple_ma_slow", "triple_ma_slow", {
        color: "#ef4444",
        lineWidth: 2,
        title: "Slow Triple",
      });

      // Trend SMA
      addOrUpdateLine("trend_sma", "trend_sma", {
        color: "#000000",
        lineWidth: 2,
        title: "Trend SMA",
      });

      // MA Exit
      addOrUpdateLine("ma_exit_line", "ma_exit_line", {
        color: "#e11d48",
        lineWidth: 2,
        lineStyle: 2,
        title: "MA Exit",
      });

      // VWAP
      addOrUpdateLine("vwap", "vwap", {
        color: "#f59e0b",
        lineWidth: 2,
        title: "VWAP",
      });

      /* Channel overlays */
      const drawChannel = (
        key,
        upperField,
        lowerField,
        lineColor,
        areaColor,
        title
      ) => {
        const upperData = getLineData(normalizedData, upperField);
        const lowerData = getLineData(normalizedData, lowerField);

        const upperKey = `${key}_upper`;
        const lowerKey = `${key}_lower`;
        const middleKey = `${key}_middle`;

        const removeChannel = () => {
          [upperKey, lowerKey, middleKey].forEach((seriesKey) => {
            const oldSeries = indicatorSeriesRef.current[seriesKey];

            if (oldSeries) {
              chart.removeSeries(oldSeries);
              delete indicatorSeriesRef.current[seriesKey];
            }
          });

          delete channelPrimitivesRef.current[key];
        };

        if (!upperData.length || !lowerData.length) {
          removeChannel();
          return;
        }

        const createOrUpdate = (seriesKey, data, options) => {
          let series = indicatorSeriesRef.current[seriesKey];

          if (!series) {
            series = chart.addSeries(LineSeries, {
              priceLineVisible: false,
              lastValueVisible: false,
              ...options,
            });

            indicatorSeriesRef.current[seriesKey] = series;
          }

          series.setData(data);
          return series;
        };

        const upperSeries = createOrUpdate(upperKey, upperData, {
          color: lineColor,
          lineWidth: 1,
          title: `${title} High`,
        });

        createOrUpdate(lowerKey, lowerData, {
          color: lineColor,
          lineWidth: 1,
          title: `${title} Low`,
        });

        const middleData = getLineData(
          normalizedData,
          `${key}_middle`
        );

        if (middleData.length) {
          createOrUpdate(middleKey, middleData, {
            color: "#64748b",
            lineWidth: 1,
            title: `${title} Middle`,
          });
        } else if (indicatorSeriesRef.current[middleKey]) {
          chart.removeSeries(indicatorSeriesRef.current[middleKey]);
          delete indicatorSeriesRef.current[middleKey];
        }

        const bandData = normalizedData
          .filter(
            (item) =>
              isValidNumber(item[upperField]) &&
              isValidNumber(item[lowerField])
          )
          .map((item) => ({
            time: item.time,
            upper: Number(item[upperField]),
            lower: Number(item[lowerField]),
          }));

        if (bandData.length > 1) {
          let primitive = channelPrimitivesRef.current[key];

          if (!primitive) {
            primitive = new ChannelBandPrimitive(
              chart,
              upperSeries,
              bandData,
              areaColor
            );

            channelPrimitivesRef.current[key] = primitive;
            upperSeries.attachPrimitive(primitive);
          } else {
            // The renderer reads from paneView.data.
            // Updating it here is enough; no rendererInstance.view needed.
            primitive.paneView.data = bandData;
            primitive.updateAllViews();
          }
        } else {
          delete channelPrimitivesRef.current[key];
        }
      };

      if (indicators.bollinger) {
        drawChannel(
          "bb",
          "bb_upper",
          "bb_lower",
          "#2563eb",
          "rgba(37, 99, 235, 0.12)",
          "Bollinger"
        );
      } else {
        drawChannel("bb", "bb_upper", "bb_lower", "#2563eb", "", "Bollinger");
      }

      if (indicators.donchian) {
        drawChannel(
          "donchian",
          "donchian_upper",
          "donchian_lower",
          "#64748b",
          "rgba(100, 116, 139, 0.1)",
          "Donchian"
        );
      } else {
        drawChannel(
          "donchian",
          "donchian_upper",
          "donchian_lower",
          "#64748b",
          "",
          "Donchian"
        );
      }

      if (indicators.atr) {
        drawChannel(
          "atr",
          "atr_upper",
          "atr_lower",
          "#f97316",
          "rgba(249, 115, 22, 0.12)",
          "ATR"
        );
      } else {
        drawChannel("atr", "atr_upper", "atr_lower", "#f97316", "", "ATR");
      }

      const timeframeChanged =
        lastFittedTimeframeRef.current !== timeframe;

      if (
        candleData.length > 0 &&
        (!hasFittedContentRef.current || timeframeChanged)
      ) {
        chart.timeScale().fitContent();

        hasFittedContentRef.current = true;
        lastFittedTimeframeRef.current = timeframe;
      }
    } catch (err) {
      console.error("Unable to update paper-trading chart:", err);
      setChartError(err?.message || "Unable to display chart data.");
    }
  }, [
    hasValidCandles,
    normalizedData,
    candleData,
    timeframe,
    indicators.bollinger,
    indicators.donchian,
    indicators.atr,
  ]);

  useEffect(() => {
    const markerApi = signalMarkersRef.current;

    if (!markerApi) return;

    const visible = showSignals ? [...normalizedMarkers] : [];

    if (focusMarker) {
      visible.push(focusMarker);
      visible.sort((a, b) => a.time - b.time);
    }

    markerApi.setMarkers(visible);
  }, [showSignals, normalizedMarkers, focusMarker, hasValidCandles]);

  const focusTime = focusMarker?.time ?? null;
  const focusKey = focusedOrder?.id ?? null;

  // Zoom in on the selected order and bring the chart into view.
  useEffect(() => {
    if (focusTime === null || !priceChartRef.current) return;

    const span = (TIMEFRAME_SECONDS[timeframe] ?? 3600) * FOCUS_SPAN_CANDLES;

    try {
      priceChartRef.current.timeScale().setVisibleRange({
        from: focusTime - span,
        to: focusTime + span,
      });
    } catch (err) {
      console.warn("Could not zoom to the selected order:", err);
    }

    cardRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focusKey, focusTime, timeframe, hasValidCandles]);

  useEffect(() => {
    if (!hasValidCandles) return;

    const series = secondarySeriesRef.current;

    if (series.rsi) {
      series.rsi.setData(getLineData(normalizedData, "rsi"));
    }

    if (series.zscore) {
      series.zscore.setData(getLineData(normalizedData, "z_score"));
    }

    if (series.macd) {
      series.macd.setData(getLineData(normalizedData, "macd"));

      series.macdSignal.setData(
        getLineData(normalizedData, "macd_signal")
      );

      series.macdHistogram.setData(
        normalizedData
          .filter((item) => isValidNumber(item.macd_histogram))
          .map((item) => ({
            time: item.time,
            value: Number(item.macd_histogram),
            color:
              Number(item.macd_histogram) >= 0
                ? "#16a34a"
                : "#dc2626",
          }))
      );
    }

    if (series.adx) {
      series.adx.setData(getLineData(normalizedData, "adx"));
      series.plusDi.setData(getLineData(normalizedData, "plus_di"));
      series.minusDi.setData(getLineData(normalizedData, "minus_di"));
    }

    if (series.normalizedA) {
      series.normalizedA.setData(
        getLineData(normalizedData, "normalized_a")
      );

      series.normalizedB.setData(
        getLineData(normalizedData, "normalized_b")
      );
    }

    if (series.correlation) {
      series.correlation.setData(
        getLineData(normalizedData, "rolling_correlation")
      );
    }
  }, [normalizedData, hasValidCandles]);

  const displayedError = chartError || error;

  return (
    <section className="sf-card paper-chart-card" ref={cardRef}>
      <div className="paper-section__heading paper-chart-card__heading">
        <div>
          <h2>Market chart</h2>
          <p>
            {symbol}
            <span className="sf-separator"> · </span>
            {timeframe}
          </p>
        </div>

        <span className={`sf-live-indicator ${isLive ? "is-live" : ""}`}>
          <i />
          {isLive ? "Live market data" : "Not live"}
        </span>
      </div>

      {focusedOrder && (
        <div className="pt-focusbar" role="status">
          <span>
            Showing the signal for order <b>#{focusedOrder.id}</b>
            {focusedOrder.detail ? ` · ${focusedOrder.detail}` : ""}
            {!focusMarker && hasValidCandles ? " (outside the loaded chart range)" : ""}
          </span>
          {onClearFocus && (
            <button type="button" className="pt-link" onClick={onClearFocus}>
              Clear
            </button>
          )}
        </div>
      )}

      {displayedError && (
        <div className="sf-empty">{displayedError}</div>
      )}

      {loading && !hasValidCandles && (
        <div className="sf-chart-placeholder">
          Loading market data...
        </div>
      )}

      {!loading && !displayedError && !hasValidCandles && (
        <div className="sf-chart-placeholder">
          No chart data is available for this session yet.
        </div>
      )}

      {hasValidCandles && (
        <>
          <div className="chart-container">
            <div className="chart-title-row">
              <h4>Price and Analysis</h4>
            </div>

            <div
              ref={priceContainerRef}
              className="paper-chart-canvas"
              style={{ width: "100%", height: 450 }}
            />
          </div>

          <div className="chart-control-row chart-control-right">
            <div className="toggle-container">
              <label className="toggle-switch">
                <input
                  type="checkbox"
                  checked={showSignals}
                  onChange={(event) =>
                    setShowSignals(event.target.checked)
                  }
                />
                <span className="toggle-slider" />
              </label>

              <span className="toggle-label-text">
                Trade Signals {showSignals ? "(On)" : "(Off)"}
              </span>
            </div>
          </div>

          {indicators.pairs && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>Logarithmic Price Tracking</h4>
                <span className="chart-subtext">
                  {symbol} compared with {secondSymbol}
                </span>
              </div>

              <div
                ref={pairsContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 300 }}
              />
            </div>
          )}

          {indicators.zscore && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>Z-Score</h4>
              </div>

              <div
                ref={zscoreContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 150 }}
              />
            </div>
          )}

          {indicators.correlation && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>Rolling Correlation</h4>
              </div>

              <div
                ref={correlationContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 150 }}
              />
            </div>
          )}

          {indicators.rsi && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>RSI</h4>
              </div>

              <div
                ref={rsiContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 150 }}
              />
            </div>
          )}

          {indicators.macd && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>MACD</h4>
              </div>

              <div
                ref={macdContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 150 }}
              />
            </div>
          )}

          {indicators.adx && (
            <div className="chart-container">
              <div className="chart-title-row">
                <h4>ADX</h4>
              </div>

              <div
                ref={adxContainerRef}
                className="indicator-chart"
                style={{ width: "100%", height: 150 }}
              />
            </div>
          )}
        </>
      )}
    </section>
  );
}
