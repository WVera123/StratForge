// Principles that can open both long and short positions on one asset.
// Pairs trading always holds one long and one short leg; rule-based trades spot (long only).
export const DIRECTION_PRINCIPLES = ["mean_reversion", "trend_following"];

export const DIRECTION_LABELS = { both: "Long and short", long: "Long only", short: "Short only" };
