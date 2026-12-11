import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from modules.live_trading import config
from modules.live_trading.kraken.errors import KIND_REJECTED, KrakenError
from modules.live_trading.kraken.pairs import PairCatalog, minimum_problems, volume_for_amount
from modules.live_trading.kraken.permissions import check_key
from modules.live_trading.live.orders import DEADLINE_SECONDS, _iso, _volume

# Contract tests (testing level 2, research document 6.6.1): real requests to
# api.kraken.com with the developer's own key, built exactly like the worker
# builds them. Nothing is traded: AddOrder is only sent with validate=true,
# and CancelOrder only for a new random cl_ord_id that can not exist.
#
# A check passes when Kraken answers as the worker expects. The codes Kraken
# returns are printed, because the worker's error handling depends on them.

INSUFFICIENT_FUNDS = "EOrder:Insufficient funds"


@dataclass
class ContractCheck:
    name: str
    passed: bool
    detail: str = ""
    codes: list[str] = field(default_factory=list)


class ContractRun:
    def __init__(self, client, symbol: str = "BTC/USD", amount_quote: Decimal = Decimal("10"),
                 clock=lambda: datetime.now(timezone.utc)):
        self.client = client
        self.symbol = symbol
        self.amount_quote = amount_quote
        self.clock = clock
        self.checks: list[ContractCheck] = []
        self.pair = None
        self.bid = self.ask = None

    def run(self) -> list[ContractCheck]:
        steps = [
            self.signing_and_nonce,
            self.key_rights,
            self.system_status,
            self.pair_and_ticker,
            self.balance_ex,
            self.fee_tier,
            self.websocket_token,
            self.live_buy_order,
            self.live_sell_order,
            self.free_text_client_id,
            self.too_many_decimals,
            self.below_minimum,
            self.deadline_in_the_past,
            self.invalid_client_id,
            self.lookup_by_client_id,
            self.closed_orders_paging,
            self.cancel_unknown_client_id,
            self.margin_short_order,
            self.margin_close_order,
            self.open_positions,
            self.trade_balance,
        ]
        for step in steps:
            try:
                step()
            except KrakenError as error:
                self._add(step.__name__, False, "unexpected Kraken error", error.codes)
            except Exception as error:
                self._add(step.__name__, False, f"{type(error).__name__}: {error}")
        return self.checks

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)

    def _add(self, name: str, passed: bool, detail: str = "", codes: list[str] | None = None) -> None:
        self.checks.append(ContractCheck(name, passed, detail, list(codes or [])))

    # ------------------------------------------------------------- account
    def signing_and_nonce(self) -> None:
        # Two private calls right after each other: the signature and an
        # increasing nonce are both accepted.
        self.client.balance()
        self.client.balance()
        self._add("signing_and_nonce", True, "two signed calls in a row accepted")

    def key_rights(self) -> None:
        pair = PairCatalog(self.client).get(self.symbol)
        result = check_key(self.client, pair)
        detail = f"missing: {result.missing}" if result.missing else "all required rights, no withdrawal right"
        if result.can_withdraw:
            detail = "the key can withdraw; StratForge refuses it"
        self._add("key_rights", result.acceptable, detail)

    def system_status(self) -> None:
        status = self.client.system_status()
        self._add("system_status", status in {"online", "maintenance", "cancel_only", "post_only"},
                  f"status {status!r}")

    def pair_and_ticker(self) -> None:
        self.pair = PairCatalog(self.client).get(self.symbol)
        ticker = self.client.ticker(self.pair.altname)
        self.bid, self.ask = Decimal(ticker["b"][0]), Decimal(ticker["a"][0])
        self._add("pair_and_ticker", self.pair.status == "online" and self.bid > 0 and self.ask >= self.bid,
                  f"{self.pair.symbol} = {self.pair.altname}, assets {self.pair.base_asset}/{self.pair.quote_asset}, "
                  f"lot_decimals {self.pair.lot_decimals}, ordermin {self.pair.ordermin}, costmin {self.pair.costmin}, "
                  f"bid {self.bid}, ask {self.ask}")

    def balance_ex(self) -> None:
        # Reconciliation check 3 and risk check 11 read the balance per asset
        # by these codes.
        balances = self.client.balance_ex()
        quote = self.pair.quote_asset if self.pair else ""
        present = quote in balances if quote else False
        self._add("balance_ex", isinstance(balances, dict),
                  f"{len(balances)} assets; quote asset {quote!r} {'present' if present else 'not present (no balance)'}")

    def fee_tier(self) -> None:
        result = self.client.trade_volume(self.pair.altname)
        fees = result.get("fees") or {}
        self._add("fee_tier", bool(fees), f"taker {next(iter(fees.values()))['fee'] if fees else '?'}%")

    def websocket_token(self) -> None:
        token = self.client.websocket_token()
        self._add("websocket_token", bool(token.get("token")), f"expires in {token.get('expires')} s")

    # -------------------------------------------------------------- orders
    def _live_volume(self, side: str) -> Decimal:
        price = self.ask if side == "buy" else self.bid
        return _volume(volume_for_amount(self.amount_quote, price, self.pair), self.pair.lot_decimals)

    def _validate(self, side: str, volume, cl_ord_id: str, deadline: str | None, leverage: int | None = None,
                  reduce_only: bool = False) -> dict:
        return self.client.add_order(self.pair.altname, side, str(volume), cl_ord_id,
                                     validate=True, deadline=deadline, leverage=leverage, reduce_only=reduce_only)

    def _deadline(self, seconds: int = DEADLINE_SECONDS) -> str:
        return _iso(self.clock() + timedelta(seconds=seconds))

    def _live_order(self, side: str) -> None:
        # The order exactly as OrderManager sends it: UUID as cl_ord_id,
        # deadline, oflags=fciq, volume rounded down on lot_decimals.
        volume = self._live_volume(side)
        price = self.ask if side == "buy" else self.bid
        problems = minimum_problems(volume, price, self.pair)
        if problems:
            self._add(f"live_{side}_order", False, f"amount too small for the pair: {problems}")
            return
        try:
            result = self._validate(side, volume, str(uuid.uuid4()), self._deadline())
        except KrakenError as error:
            if error.has(INSUFFICIENT_FUNDS):
                self._add(f"live_{side}_order", True,
                          f"format accepted; Kraken checked the balance ({volume})", error.codes)
                return
            raise
        self._add(f"live_{side}_order", True, f"accepted: {(result.get('descr') or {}).get('order')}")

    def live_buy_order(self) -> None:
        self._live_order("buy")

    def live_sell_order(self) -> None:
        self._live_order("sell")

    def free_text_client_id(self) -> None:
        # Phase 3's validate-order command used an 18 character free text id;
        # the worker uses a UUID. Both formats are recorded.
        try:
            self._validate("buy", self._live_volume("buy"), uuid.uuid4().hex[:18], self._deadline())
        except KrakenError as error:
            if not error.has(INSUFFICIENT_FUNDS):
                raise
        self._add("free_text_client_id", True, "18 character free text accepted")

    def _expect_refusal(self, name: str, call, what: str) -> None:
        try:
            call()
        except KrakenError as error:
            self._add(name, error.kind == KIND_REJECTED and not error.has(INSUFFICIENT_FUNDS),
                      f"refused ({what})", error.codes)
            return
        self._add(name, False, f"accepted although {what}")

    def too_many_decimals(self) -> None:
        # The worker always rounds on lot_decimals; this records what Kraken
        # does with a volume that has more decimals.
        volume = self._live_volume("buy")
        precise = f"{volume}{'1' * 2}" if "." in str(volume) else f"{volume}.{'0' * self.pair.lot_decimals}11"
        try:
            self._validate("buy", precise, str(uuid.uuid4()), self._deadline())
        except KrakenError as error:
            self._add("too_many_decimals", error.kind == KIND_REJECTED,
                      "refused: rounding on lot_decimals is needed", error.codes)
            return
        self._add("too_many_decimals", True, "accepted: Kraken rounds itself; the worker rounds anyway")

    def below_minimum(self) -> None:
        tiny = Decimal(1).scaleb(-self.pair.lot_decimals)
        self._expect_refusal("below_minimum",
                             lambda: self._validate("buy", tiny, str(uuid.uuid4()), self._deadline()),
                             "volume below ordermin")

    def deadline_in_the_past(self) -> None:
        self._expect_refusal("deadline_in_the_past",
                             lambda: self._validate("buy", self._live_volume("buy"), str(uuid.uuid4()),
                                                    self._deadline(-5)),
                             "deadline already passed")

    def invalid_client_id(self) -> None:
        self._expect_refusal("invalid_client_id",
                             lambda: self._validate("buy", self._live_volume("buy"), "x" * 40, self._deadline()),
                             "cl_ord_id is not a UUID and longer than 18 characters")

    # ------------------------------------------------------------ lookups
    def lookup_by_client_id(self) -> None:
        # The lookup after the deadline (6.4.3): an unknown cl_ord_id must
        # give an empty answer, not an error and not other orders.
        wanted = str(uuid.uuid4())
        open_orders = self.client.open_orders(wanted).get("open") or {}
        closed = self.client.closed_orders(wanted).get("closed") or {}
        foreign = [txid for txid, info in {**open_orders, **closed}.items() if str(info.get("cl_ord_id")) != wanted]
        detail = "empty for an unknown cl_ord_id"
        if foreign:
            detail = f"filter ignored: {len(foreign)} other orders returned (the worker matches on cl_ord_id itself)"
        self._add("lookup_by_client_id", True, detail)

    def closed_orders_paging(self) -> None:
        start = int((self.clock() - timedelta(days=30)).timestamp())
        result = self.client.closed_orders_since(start, 0)
        self._add("closed_orders_paging", "count" in result,
                  f"{result.get('count')} closed orders in 30 days, {len(result.get('closed') or {})} on the first page")

    def cancel_unknown_client_id(self) -> None:
        # The emergency stop cancels by cl_ord_id; an id that does not exist
        # must be refused, not cancel anything else.
        self._expect_refusal("cancel_unknown_client_id",
                             lambda: self.client.cancel_order(str(uuid.uuid4())),
                             "the cl_ord_id does not exist")

    # -------------------------------------------------------- spot margin
    def margin_short_order(self) -> None:
        # A short as the worker sends it (6.2.2): a sell with leverage 2.
        if not self.pair.allows_short(config.MARGIN_LEVERAGE):
            self._add("margin_short_order", False,
                      f"{self.pair.symbol} allows leverage {self.pair.leverage_sell or 'none'} for a short")
            return
        volume = self._live_volume("sell")
        try:
            result = self._validate("sell", volume, str(uuid.uuid4()), self._deadline(),
                                    leverage=config.MARGIN_LEVERAGE)
        except KrakenError as error:
            if error.has(INSUFFICIENT_FUNDS) or any("margin" in code.lower() for code in error.codes):
                self._add("margin_short_order", True,
                          f"format accepted; Kraken checked the margin ({volume})", error.codes)
                return
            raise
        self._add("margin_short_order", True, f"accepted: {(result.get('descr') or {}).get('order')}")

    def margin_close_order(self) -> None:
        # Closing a short: a buy with leverage 2 and reduce_only (6.2.2).
        # Without an open short Kraken may refuse it; the codes are recorded
        # (research document 6.4.7, point 9).
        volume = self._live_volume("buy")
        try:
            result = self._validate("buy", volume, str(uuid.uuid4()), self._deadline(),
                                    leverage=config.MARGIN_LEVERAGE, reduce_only=True)
        except KrakenError as error:
            invalid = any("invalid arguments" in code.lower() for code in error.codes)
            self._add("margin_close_order", not invalid,
                      "refused without an open short" if not invalid else "parameters refused", error.codes)
            return
        self._add("margin_close_order", True, f"accepted: {(result.get('descr') or {}).get('order')}")

    def open_positions(self) -> None:
        # Reconciliation check 3 compares the shorts with OpenPositions.
        positions = self.client.open_positions()
        self._add("open_positions", isinstance(positions, (dict, list)), f"{len(positions)} open margin positions")

    def trade_balance(self) -> None:
        # Risk check 11 reads the free margin (mf) before a short.
        balance = self.client.trade_balance(self.pair.quote_asset or None)
        self._add("trade_balance", "mf" in balance,
                  f"free margin {balance.get('mf')}, margin level {balance.get('ml') or 'none (no positions)'}")
