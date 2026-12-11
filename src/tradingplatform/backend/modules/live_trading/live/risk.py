# Risk Manager of Automated Trading (research document 6.5.2 and
# 6.5.3): the limits of a live session, the 11 checks before every order,
# and the monitor that pauses a session on a loss limit or missing data.
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from modules.live_trading import config
from modules.live_trading.kraken.errors import KrakenError, KrakenTransportError
from modules.live_trading.kraken.pairs import minimum_problems

logger = logging.getLogger(__name__)

# Status reasons of orders refused by the Risk Manager start with this text,
# so they are not counted as orders refused by Kraken (6.5.3).
RISK_REASON_PREFIX = "Risk check"

# Orders that only reduce a position: a stop and level 2 of the emergency stop.
EXIT_SIGNALS = ("exit_manual", "exit_emergency")
EMERGENCY_EXIT_SIGNAL = "exit_emergency"

# Kraken's engine status is asked at most this often.
ENGINE_STATUS_SECONDS = 30
# Margin on the session amount for check 6: rounding and the fee reserve.
EXPOSURE_MARGIN = 1.02


# Limit name, whether it must be a whole number, and whether it is a
# percentage. There is no system maximum (6.5.2); a percentage above 100
# has no meaning.
LIMITS = {
    "maxOrderAmount": (False, False),
    "ordersPerHour": (True, False),
    "ordersPerDay": (True, False),
    "dailyLossPct": (False, True),
    "sessionLossPct": (False, True),
    "maxPriceDeviationPct": (False, True),
    "maxSpreadPct": (False, True),
}


class InvalidLimits(ValueError):
    pass


def default_limits(amount: float, allocation: float, paper_rates: tuple[int, int] = (0, 0)) -> dict:
    # Defaults of 6.5.2. The order rates follow the strategy's own behaviour
    # in Paper Trading: three times the busiest hour and day.
    per_hour, per_day = paper_rates
    return {
        "maxOrderAmount": round(float(amount) * float(allocation), 2),
        "ordersPerHour": config.ORDER_RATE_FACTOR * per_hour if per_hour else config.DEFAULT_ORDERS_PER_HOUR,
        "ordersPerDay": config.ORDER_RATE_FACTOR * per_day if per_day else config.DEFAULT_ORDERS_PER_DAY,
        "dailyLossPct": config.DEFAULT_DAILY_LOSS_PCT,
        "sessionLossPct": config.DEFAULT_SESSION_LOSS_PCT,
        "maxPriceDeviationPct": config.DEFAULT_PRICE_DEVIATION_PCT,
        "maxSpreadPct": config.DEFAULT_SPREAD_PCT,
    }


def apply_overrides(limits: dict, overrides: dict | None) -> dict:
    # The user may set every limit lower or higher than the default (6.5.2).
    result = dict(limits)
    for name, value in (overrides or {}).items():
        if value is None:
            continue
        if name not in LIMITS:
            raise InvalidLimits(f"Unknown limit {name}.")
        whole, percentage = LIMITS[name]
        value = int(value) if whole else float(value)
        if value <= 0:
            raise InvalidLimits(f"{name} must be above 0.")
        if percentage and value > 100:
            raise InvalidLimits(f"{name} must be at most 100%.")
        result[name] = value
    return result


def session_limits(session: dict) -> dict:
    stored = session.get("risk_limits") or {}
    settings = session.get("settings") or {}
    allocation = settings.get("positionAllocation", 1.0) or 1.0
    return {**default_limits(float(session.get("initial_capital") or 0), float(allocation)), **stored}


def _quote_for(quotes, instrument_id: int):
    # quotes is one Quote (single-pair session) or {instrument_id: Quote}.
    if isinstance(quotes, dict):
        return quotes.get(int(instrument_id))
    return quotes


def _close_price(position: dict, quotes) -> float:
    # The price at which the position can be closed now: the bid for a long,
    # the ask for a short; without a quote the last known price.
    quantity = float(position.get("quantity") or 0)
    quote = _quote_for(quotes, int(position["instrument_id"]))
    price = None
    if quote is not None:
        price = quote.bid if quantity > 0 else quote.ask
    return float(price or position.get("current_price") or 0)


def session_equity(session: dict, positions: list[dict], quotes) -> float:
    # Liquidation value of the session. A rule-based session pays its long
    # position in full: cash plus the position at the bid. Other sessions
    # may go short through spot margin (6.2.2); their cash only changes by
    # fees and realised results, so the open result is added.
    value = float(session.get("cash") or 0)
    spot = str(session.get("principle", "")) == "rule_based"
    for position in positions:
        quantity = float(position.get("quantity") or 0)
        if abs(quantity) <= 1e-12:
            continue
        price = _close_price(position, quotes)
        if spot:
            value += quantity * price
        else:
            value += (price - float(position.get("average_entry_price") or 0)) * quantity
    return value


def opens_exposure(order: dict) -> bool:
    # True for an order that opens or adds to a position: a spot buy or a
    # margin sell that opens a short. A spot sell and a margin buy with
    # reduce_only lower the risk and are never blocked by a limit.
    if order.get("reduce_only"):
        return False
    return order["side"] == "buy" or bool(order.get("leverage"))


def loss_problem(session: dict, limits: dict, equity: float, day_start_equity: float) -> str | None:
    # Loss limits as a percentage of the session amount (6.5.2).
    amount = float(session.get("initial_capital") or 0)
    if amount <= 0:
        return None
    session_loss = (amount - equity) / amount * 100
    if session_loss >= float(limits["sessionLossPct"]):
        return (f"session loss limit reached: {amount - equity:.2f} lost "
                f"({session_loss:.1f}% of {amount:g}, limit {float(limits['sessionLossPct']):g}%)")
    daily_loss = (day_start_equity - equity) / amount * 100
    if daily_loss >= float(limits["dailyLossPct"]):
        return (f"daily loss limit reached: {day_start_equity - equity:.2f} lost today "
                f"({daily_loss:.1f}% of {amount:g}, limit {float(limits['dailyLossPct']):g}%)")
    return None


def day_start_equity(repository, session: dict, equity: float, today: str) -> float:
    # The equity at the first check of the UTC day is the start of that day.
    state = session.get("risk_state") or {}
    if state.get("day") == today and state.get("dayStartEquity") is not None:
        return float(state["dayStartEquity"])
    repository.set_risk_state(int(session["id"]), {"day": today, "dayStartEquity": equity})
    session["risk_state"] = {"day": today, "dayStartEquity": equity}
    return equity


@dataclass(frozen=True)
class RiskRefusal:
    check: int
    reason: str
    # Pause the session: the strategy behaves differently than tested, or the
    # database and Kraken disagree (6.5.3).
    pause: bool = False

    @property
    def status_reason(self) -> str:
        return f"{RISK_REASON_PREFIX} {self.check}: {self.reason}"


class RiskManager:
    # The 11 checks before every order, in a fixed order (6.5.2). The first
    # check that fails stops the order.
    def __init__(self, repository, clock=lambda: datetime.now(timezone.utc), monotonic=time.monotonic):
        self.repository = repository
        self.clock = clock
        self.monotonic = monotonic
        self._engine_status: tuple[float, str] | None = None

    def check(self, order: dict, session: dict, client, pair, volume: Decimal, quote) -> RiskRefusal | None:
        signal = str(order.get("signal") or "")
        buying = order["side"] == "buy"
        opening = opens_exposure(order)
        limits = session_limits(session)
        session_id = int(session["id"])
        user_id = int(session["user_id"])

        # 1. No emergency stop. Level 2 may still sell its positions.
        emergency = self.repository.get_emergency(user_id)
        if emergency and not (int(emergency["level"]) == 2 and signal == EMERGENCY_EXIT_SIGNAL):
            return RiskRefusal(1, "the emergency stop is active")

        # 2. Kraken's trading engine is online (6.4.3). Not the session's fault: no pause.
        engine_status = self._kraken_status(client)
        if engine_status != "online":
            return RiskRefusal(2, f"Kraken's trading engine is {engine_status or 'unreachable'}")

        # 3. A fresh bid/ask, no fallback to the candle price.
        if quote is None or not quote.bid or not quote.ask:
            return RiskRefusal(3, "no fresh bid/ask from Kraken")

        # 4. No other unfinished order of the session on this pair (ATN-12).
        # A pairs trading session sends one order per leg at the same candle.
        if any(int(o["id"]) != int(order["id"]) and int(o["instrument_id"]) == int(order["instrument_id"])
               for o in self.repository.get_unfinished_orders(session_id)):
            return RiskRefusal(4, "another order of the session on this pair is not finished yet")

        price = float(quote.ask if buying else quote.bid)
        value = float(volume) * price
        positions = self.repository.get_positions(session_id)
        quotes = {int(order["instrument_id"]): quote}

        if opening:
            # Checks 5 to 8 only for orders that open or add to a position: a
            # closing order is never blocked by a limit, it lowers the risk.
            # Checks 5 and 6 look for a calculation error, so they use the
            # price of the decision; a price move since then is check 9.
            decision_value = float(volume) * float(order.get("ask" if buying else "bid") or price)
            if decision_value > float(limits["maxOrderAmount"]) + 1e-9:
                return RiskRefusal(5, f"order value {decision_value:.2f} is above the maximum of "
                                      f"{float(limits['maxOrderAmount']):g}", pause=True)

            refusal = self._exposure(session, positions, decision_value, quotes)
            if refusal:
                return refusal

            refusal = self._order_rate(session_id, limits)
            if refusal:
                return refusal

            equity = session_equity(session, positions, quotes)
            start = day_start_equity(self.repository, session, equity, self.clock().date().isoformat())
            problem = loss_problem(session, limits, equity, start)
            if problem:
                return RiskRefusal(8, problem, pause=True)

        # 9. The price did not move away from the signal candle's close.
        mid = (float(quote.bid) + float(quote.ask)) / 2
        reference = float(order.get("reference_price") or 0)
        if reference > 0:
            deviation = abs(mid - reference) / reference * 100
            if deviation > float(limits["maxPriceDeviationPct"]):
                return RiskRefusal(9, f"mid price {mid:.2f} is {deviation:.2f}% away from {reference:.2f} "
                                      f"(limit {float(limits['maxPriceDeviationPct']):g}%)")

        # 10. Absolute spread limit (6.5.2), also for exits.
        spread = (float(quote.ask) - float(quote.bid)) / mid * 100
        if spread > float(limits["maxSpreadPct"]):
            return RiskRefusal(10, f"spread {spread:.3f}% is above {float(limits['maxSpreadPct']):g}%")

        # 11. Kraken's minimums, margin on the pair for a short, and enough
        # balance or free margin, including the fee.
        problems = minimum_problems(volume, Decimal(str(price)), pair)
        if problems:
            return RiskRefusal(11, " ".join(problems))
        leverage = order.get("leverage")
        if leverage and opening and not pair.allows_short(int(leverage)):
            return RiskRefusal(11, f"Kraken allows no short with leverage {leverage} on {pair.symbol}", pause=True)
        if leverage:
            return self._free_margin(client, pair, opening, int(leverage), value, session)
        return self._balance(client, pair, buying, volume, value, session)

    def _exposure(self, session: dict, positions: list[dict], value: float, quotes) -> RiskRefusal | None:
        # 6. All positions after the order, long and short together, stay
        # within the session amount, or its equity after a profit. A short is
        # never larger than the session amount either, so the exposure stays
        # 1x (6.2.2). There is no maximum per user: the balance and the free
        # margin at Kraken limit all sessions together (check 11).
        held = sum(abs(float(p.get("quantity") or 0)) * _close_price(p, quotes) for p in positions)
        after = held + value
        equity = session_equity(session, positions, quotes)
        allowed = max(float(session.get("initial_capital") or 0), equity) * EXPOSURE_MARGIN
        if after > allowed:
            return RiskRefusal(6, f"position after the order {after:.2f} is above the session maximum of "
                                  f"{allowed:.2f}", pause=True)
        return None

    def _order_rate(self, session_id: int, limits: dict) -> RiskRefusal | None:
        # 7. The strategy does not trade much more often than in Paper Trading.
        now = self.clock()
        for window, name, label in ((timedelta(hours=1), "ordersPerHour", "hour"),
                                    (timedelta(days=1), "ordersPerDay", "24 hours")):
            count = self.repository.count_sent_orders(session_id, now - window)
            if count >= int(limits[name]):
                return RiskRefusal(7, f"{count} orders in the last {label}, the limit is {int(limits[name])}",
                                   pause=True)
        return None

    def _balance(self, client, pair, buying: bool, volume: Decimal, value: float, session: dict) -> RiskRefusal | None:
        # A Kraken error here is handled like any other error before sending:
        # the order is not placed, a key error pauses all sessions (6.5.3).
        balances = client.balance_ex()

        def available(asset: str) -> float:
            entry = balances.get(asset) or {}
            return float(entry.get("balance") or 0) - float(entry.get("hold_trade") or 0)

        if buying:
            fee = float((session.get("settings") or {}).get("takerFee") or 0) / 100
            needed = value * (1 + fee)
            have = available(pair.quote_asset)
            if have + 1e-9 < needed:
                return RiskRefusal(11, f"{have:.2f} {pair.quote_asset} available, {needed:.2f} needed "
                                       "including the fee", pause=True)
        else:
            have = available(pair.base_asset)
            if have + 1e-12 < float(volume):
                return RiskRefusal(11, f"{have:.8f} {pair.base_asset} available, {volume} needed", pause=True)
        return None

    def _free_margin(self, client, pair, opening: bool, leverage: int, value: float,
                     session: dict) -> RiskRefusal | None:
        # A short needs free margin, not the coin: Kraken lends it. The margin
        # is the order value divided by the leverage (6.2.2). Closing a short
        # with reduce_only lowers the margin in use and needs no check.
        if not opening:
            return None
        balance = client.trade_balance(pair.quote_asset or None)
        fee = float((session.get("settings") or {}).get("takerFee") or 0) / 100
        needed = value / leverage + value * fee
        have = float(balance.get("mf") or 0)
        if have + 1e-9 < needed:
            return RiskRefusal(11, f"{have:.2f} free margin, {needed:.2f} needed for a short of {value:.2f} "
                                   f"with leverage {leverage}, including the fee", pause=True)
        return None

    def _kraken_status(self, client) -> str:
        cached = self._engine_status
        if cached and self.monotonic() - cached[0] < ENGINE_STATUS_SECONDS:
            return cached[1]
        try:
            engine_status = client.system_status()
        except (KrakenError, KrakenTransportError) as error:
            logger.warning("Kraken system status could not be read: %s", error)
            return ""
        self._engine_status = (self.monotonic(), engine_status)
        return engine_status


class RiskMonitor:
    # Runs in the worker every few seconds, next to the order flow: a loss
    # limit or missing market data pauses a session even when no order is
    # placed (6.5.3). A pause never closes a position.
    def __init__(self, repository, quote_fn, pause_fn, clock=lambda: datetime.now(timezone.utc),
                 monotonic=time.monotonic):
        self.repository = repository
        self.quote_fn = quote_fn
        self.pause_fn = pause_fn
        self.clock = clock
        self.monotonic = monotonic
        self._missing_since: dict[int, float] = {}

    def run_once(self) -> None:
        for session in self.repository.list_live_sessions(("running",)):
            try:
                self._check(session)
            except Exception:
                logger.exception("Risk monitor failed for live session %s", session["id"])

    def _check(self, session: dict) -> None:
        # Both legs for a pairs trading session.
        instruments = [int(session["instrument_id"])]
        if session.get("instrument2_id") is not None:
            instruments.append(int(session["instrument2_id"]))

        quotes = {}
        for instrument_id in instruments:
            quote = self.quote_fn(instrument_id)
            if quote is None or not quote.bid or not quote.ask:
                since = self._missing_since.setdefault(instrument_id, self.monotonic())
                if self.monotonic() - since >= config.MARKET_DATA_PAUSE_SECONDS:
                    self.pause_fn(int(session["id"]),
                                  f"no market data for {config.MARKET_DATA_PAUSE_SECONDS // 60} minutes")
                return
            self._missing_since.pop(instrument_id, None)
            quotes[instrument_id] = quote

        positions = self.repository.get_positions(int(session["id"]))
        equity = session_equity(session, positions, quotes)
        start = day_start_equity(self.repository, session, equity, self.clock().date().isoformat())
        problem = loss_problem(session, session_limits(session), equity, start)
        if problem:
            self.pause_fn(int(session["id"]), problem)
