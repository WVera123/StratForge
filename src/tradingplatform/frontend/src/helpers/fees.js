// Kraken's highest spot taker fee in percent (30-day volume under $ 2,500).
// Used when no fee has been saved, so results are never too optimistic.
export const DEFAULT_TAKER_FEE = 0.8;

// Maker fee of the same tier (limit orders). Stored only: signals are
// executed as market orders, so only the taker fee is charged.
export const DEFAULT_MAKER_FEE = 0.4;
