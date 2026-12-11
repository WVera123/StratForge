import uuid
from decimal import Decimal

from modules.live_trading.kraken.errors import KIND_REJECTED, KrakenError
from modules.live_trading.kraken.pairs import PairCatalog, minimum_problems, volume_for_amount

# Phase 3 operations that need the user's key. The worker runs them for a job
# from the API; the CLI runs them directly with the developer's own key.

SIDES = {"buy", "sell"}


def fetch_fees(client, catalog: PairCatalog, symbol: str) -> dict:
    # The actual fee tier of the user (RISK-18, research document 6.2.3).
    pair = catalog.get(symbol)
    result = client.trade_volume(pair.altname)

    taker = Decimal(next(iter((result.get("fees") or {}).values()))["fee"])
    maker_fees = result.get("fees_maker") or {}
    maker = Decimal(next(iter(maker_fees.values()))["fee"]) if maker_fees else None

    return {
        "symbol": pair.symbol,
        "kraken_pair": pair.altname,
        "taker_fee_pct": str(taker),
        "maker_fee_pct": None if maker is None else str(maker),
        "round_trip_fee_pct": str(2 * taker),
        "volume_30d": result.get("volume"),
        "volume_currency": result.get("currency"),
    }


def fetch_start_info(client, catalog: PairCatalog, symbol: str) -> dict:
    # Before going live: the fee tier and the quote currency that is free on
    # Kraken (balance minus what open orders hold). Only the user can deposit
    # it, on Kraken itself.
    fees = fetch_fees(client, catalog, symbol)
    pair = catalog.get(symbol)
    entry = (client.balance_ex() or {}).get(pair.quote_asset) or {}
    available = Decimal(str(entry.get("balance") or 0)) - Decimal(str(entry.get("hold_trade") or 0))
    return {**fees, "quote_asset": pair.quote_asset, "available_quote": str(available)}


def validate_order(client, catalog: PairCatalog, symbol: str, side: str, amount_quote: Decimal) -> dict:
    # Builds the market order the live session would send and lets Kraken
    # check it with validate=true: nothing is traded.
    if side not in SIDES:
        raise ValueError(f"Side must be one of {sorted(SIDES)}.")
    if amount_quote <= 0:
        raise ValueError("Amount must be positive.")

    pair = catalog.get(symbol)
    ticker = client.ticker(pair.altname)
    bid, ask = Decimal(ticker["b"][0]), Decimal(ticker["a"][0])
    price = ask if side == "buy" else bid
    volume = volume_for_amount(amount_quote, price, pair)

    order = {
        "symbol": pair.symbol,
        "kraken_pair": pair.altname,
        "side": side,
        "volume": str(volume),
        "price_estimate": str(price),
        "bid": str(bid),
        "ask": str(ask),
        "ordermin": str(pair.ordermin),
        "costmin": None if pair.costmin is None else str(pair.costmin),
        "pair_status": pair.status,
    }

    problems = minimum_problems(volume, price, pair)
    if pair.status != "online":
        problems.append(f"Kraken pair status is {pair.status}, not online.")
    if problems:
        return {**order, "valid": False, "sent_to_kraken": False, "problems": problems}

    try:
        result = client.add_order(pair.altname, side, str(volume), uuid.uuid4().hex[:18], validate=True)
    except KrakenError as error:
        if error.kind != KIND_REJECTED:
            raise
        # Kraken refused the order itself, e.g. EOrder:Insufficient funds.
        return {**order, "valid": False, "sent_to_kraken": True, "problems": error.codes}

    return {
        **order,
        "valid": True,
        "sent_to_kraken": True,
        "problems": [],
        "kraken_description": (result.get("descr") or {}).get("order"),
    }
