// Gain and loss colours for the canvas charts. They come from the brand tokens
// (--sf-gain, --sf-gain-text, --sf-loss) so the colour-blind palette
// (data-pnl-colors="cvd" on <html>) also applies to the charts.

const FALLBACK = {
  gain: "#12876F",
  gainText: "#0D7A65",
  loss: "#C2410C"
};

const cache = new Map();

function readTokens() {
  if (typeof document === "undefined") return FALLBACK;

  const root = document.documentElement;
  const key = root.dataset.pnlColors || "default";
  if (cache.has(key)) return cache.get(key);

  const style = getComputedStyle(root);
  const read = (name, fallback) => style.getPropertyValue(name).trim() || fallback;
  const colors = {
    gain: read("--sf-gain", FALLBACK.gain),
    gainText: read("--sf-gain-text", FALLBACK.gainText),
    loss: read("--sf-loss", FALLBACK.loss)
  };
  cache.set(key, colors);
  return colors;
}

// Candle bodies, outlines and lines (3:1 is enough here).
export function gainColor() {
  return readTokens().gain;
}

// Anything that carries text: markers with a label, price-line labels, legends.
export function gainTextColor() {
  return readTokens().gainText;
}

export function lossColor() {
  return readTokens().loss;
}

// Rising candles are hollow (outline only), falling candles are filled, so
// direction never depends on colour alone.
export function candleColors() {
  const { gain, loss } = readTokens();
  return {
    upColor: "rgba(0, 0, 0, 0)",
    downColor: loss,
    borderUpColor: gain,
    borderDownColor: loss,
    wickUpColor: gain,
    wickDownColor: loss
  };
}
