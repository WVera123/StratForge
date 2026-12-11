import time
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

# Kraken uses its own names for some assets in wsname (XBT for BTC).
ASSET_ALIASES = {"XBT": "BTC", "XDG": "DOGE"}

CATALOG_MAX_AGE_SECONDS = 3600


@dataclass(frozen=True)
class PairInfo:
    symbol: str
    altname: str
    ordermin: Decimal
    costmin: Decimal | None
    lot_decimals: int
    cost_decimals: int
    pair_decimals: int
    status: str
    # Kraken's asset codes for Balance/BalanceEx, e.g. "XXBT" and "ZUSD".
    base_asset: str = ""
    quote_asset: str = ""
    # Kraken's key of the pair ("XXBTZEUR"), used by OpenPositions.
    name: str = ""
    # Leverage Kraken allows for a short; empty when the pair has no margin (6.2.2).
    leverage_sell: tuple[int, ...] = ()

    def allows_short(self, leverage: int) -> bool:
        return int(leverage) in self.leverage_sell

    def matches(self, kraken_pair: str) -> bool:
        return str(kraken_pair) in (self.name, self.altname)


def _normalize(symbol: str) -> str:
    base, _, quote = symbol.upper().partition("/")
    return f"{ASSET_ALIASES.get(base, base)}/{ASSET_ALIASES.get(quote, quote)}"


def find_pair(asset_pairs: dict, symbol: str) -> PairInfo:
    # StratForge stores pairs as "BTC/USD" (instruments.symbol); Kraken's
    # wsname is "XBT/USD" and AddOrder needs the altname ("XBTUSD").
    wanted = _normalize(symbol)

    for key, entry in asset_pairs.items():
        wsname = entry.get("wsname")
        if wsname and _normalize(wsname) == wanted:
            costmin = entry.get("costmin")
            return PairInfo(
                symbol=wanted,
                altname=entry["altname"],
                ordermin=Decimal(entry["ordermin"]),
                costmin=Decimal(costmin) if costmin else None,
                lot_decimals=int(entry["lot_decimals"]),
                cost_decimals=int(entry.get("cost_decimals", 2)),
                pair_decimals=int(entry["pair_decimals"]),
                status=entry.get("status", "online"),
                base_asset=entry.get("base", ""),
                quote_asset=entry.get("quote", ""),
                name=key,
                leverage_sell=tuple(int(value) for value in entry.get("leverage_sell") or ()),
            )

    raise ValueError(f"Kraken has no spot pair {symbol}.")


class PairCatalog:
    # AssetPairs is public and changes rarely, so it is cached for an hour.
    def __init__(self, client, clock=time.monotonic):
        self._client = client
        self._clock = clock
        self._pairs = None
        self._loaded_at = 0.0

    def get(self, symbol: str) -> PairInfo:
        if self._pairs is None or self._clock() - self._loaded_at > CATALOG_MAX_AGE_SECONDS:
            self._pairs = self._client.asset_pairs()
            self._loaded_at = self._clock()
        return find_pair(self._pairs, symbol)


def volume_for_amount(amount_quote: Decimal, price: Decimal, pair: PairInfo) -> Decimal:
    # Rounded down, so the order never costs more than the amount.
    step = Decimal(1).scaleb(-pair.lot_decimals)
    return (amount_quote / price).quantize(step, rounding=ROUND_DOWN)


def minimum_problems(volume: Decimal, price: Decimal, pair: PairInfo) -> list[str]:
    # Risk check 11 (research document 6.5.2): above ordermin and costmin.
    problems = []
    if volume < pair.ordermin:
        problems.append(f"Volume {volume} is below the minimum of {pair.ordermin} for {pair.symbol}.")
    if pair.costmin is not None and volume * price < pair.costmin:
        problems.append(f"Order value {volume * price:.2f} is below the minimum of {pair.costmin} for {pair.symbol}.")
    return problems
