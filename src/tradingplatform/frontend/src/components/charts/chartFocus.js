import { useEffect } from "react";

// Shared "show this trade/order in the price chart" behaviour.
// A focus object looks like { key, timestamp, action, title, detail } and may
// carry a tone ("pink", "amber") and marker color of the step it belongs to.

export const FOCUS_COLOR = "#5D5FEF";
export const FOCUS_SPAN_CANDLES = 30;

export function toUnixSeconds(timestamp) {
  if (timestamp === null || timestamp === undefined) return null;
  if (typeof timestamp === "number") {
    return timestamp > 1e12 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
  }
  const milliseconds = new Date(timestamp).getTime();
  return Number.isFinite(milliseconds) ? Math.floor(milliseconds / 1000) : null;
}

// Sorted, de-duplicated candle times (unix seconds) of a chart data set.
export function candleTimesFromData(data) {
  if (!Array.isArray(data)) return [];
  const times = data
    .map((item) => toUnixSeconds(item?.timestamp ?? item?.time))
    .filter((time) => time !== null)
    .sort((a, b) => a - b);
  return times.filter((time, index) => index === 0 || time !== times[index - 1]);
}

// Last candle that opened at or before the timestamp; null when the
// timestamp lies outside the loaded candles.
export function snapToCandleTime(times, timestamp) {
  const target = toUnixSeconds(timestamp);
  if (target === null || !times.length) return null;
  if (target < times[0]) return null;

  let low = 0;
  let high = times.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (times[middle] <= target) low = middle;
    else high = middle - 1;
  }

  const spacing = times.length > 1 ? times[times.length - 1] - times[times.length - 2] : 0;
  if (spacing > 0 && target > times[times.length - 1] + spacing) return null;
  return times[low];
}

function actionKind(action) {
  const value = String(action || "").toLowerCase();
  if (value === "buy" || value === "long") return "up";
  if (value === "short") return "down";
  return "exit";
}

export function buildFocusMarker(time, focus) {
  if (time === null || !focus) return null;
  const kind = actionKind(focus.action);
  return {
    time,
    position: kind === "up" ? "belowBar" : "aboveBar",
    color: focus.color ?? FOCUS_COLOR,
    shape: kind === "up" ? "arrowUp" : kind === "down" ? "arrowDown" : "circle",
    text: focus.markerText ?? focus.title ?? "Selected",
    size: 2,
  };
}

// Replaces any regular marker on the focused candle with the focus marker.
export function withFocusMarker(markers, times, focus) {
  const time = focus ? snapToCandleTime(times, focus.timestamp) : null;
  const marker = buildFocusMarker(time, focus);
  if (!marker) return markers;
  return [...markers.filter((item) => item.time !== time), marker].sort((a, b) => a.time - b.time);
}

// Zooms the chart to about 30 candles either side of the focused trade and
// scrolls the chart into view. Linked indicator charts follow through their
// logical-range sync.
export function useFocusZoom({ chartRef, times, focus, containerRef, dataKey, scrollBlock = "center" }) {
  const focusTime = focus ? snapToCandleTime(times, focus.timestamp) : null;
  const focusKey = focus?.key ?? null;

  useEffect(() => {
    if (focusTime === null) return;
    const chart = chartRef.current;

    if (chart) {
      try {
        const timeScale = chart.timeScale();
        const index = typeof timeScale.timeToIndex === "function"
          ? timeScale.timeToIndex(focusTime, true)
          : null;

        if (index !== null && index !== undefined) {
          timeScale.setVisibleLogicalRange({
            from: index - FOCUS_SPAN_CANDLES,
            to: index + FOCUS_SPAN_CANDLES,
          });
        } else {
          const position = times.indexOf(focusTime);
          const from = times[Math.max(0, position - FOCUS_SPAN_CANDLES)];
          const to = times[Math.min(times.length - 1, position + FOCUS_SPAN_CANDLES)];
          if (from < to) timeScale.setVisibleRange({ from, to });
        }
      } catch (err) {
        console.warn("Could not zoom to the selected trade:", err);
      }
    }

    containerRef?.current?.scrollIntoView({ behavior: "smooth", block: scrollBlock });
  }, [focusKey, focusTime, dataKey, chartRef, containerRef, times, scrollBlock]);

  return { focusTime, inRange: focusTime !== null };
}
