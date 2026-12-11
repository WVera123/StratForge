import time
import urllib.parse
from datetime import datetime, timezone
from typing import Callable

import httpx

from modules.live_trading import config
from modules.live_trading.kraken.errors import (
    KIND_TEMPORARY,
    KrakenError,
    KrakenTransportError,
    LiveTradingDisabledError,
)
from modules.live_trading.kraken.signing import NonceCounter, sign_request

# Response fields that must not end up in the API log.
REDACTED_RESPONSE_FIELDS = {"token"}


def _redact(value):
    if isinstance(value, dict):
        return {k: ("***" if k in REDACTED_RESPONSE_FIELDS else _redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


class KrakenRestClient:
    # Signs and sends Kraken REST requests (research document 8.2, Kraken
    # Trading Client). Every request is passed to api_log without the API key
    # and signature (RISK-19, ATN-02).
    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        http: httpx.Client | None = None,
        nonce: NonceCounter | None = None,
        api_log: Callable[[dict], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        base_url: str | None = None,
    ):
        self._api_key = api_key
        self._api_secret = api_secret
        self._http = http or httpx.Client(timeout=config.REQUEST_TIMEOUT_SECONDS)
        self._nonce = nonce or NonceCounter()
        self._api_log = api_log
        self._sleep = sleep
        self._base_url = (base_url or config.KRAKEN_API_URL).rstrip("/")

    def close(self) -> None:
        self._http.close()

    def _log(self, endpoint: str, params: dict, started_at: datetime, http_status=None, response=None, error=None):
        if self._api_log is None:
            return
        self._api_log({
            "endpoint": endpoint,
            "request_params": params,
            "http_status": http_status,
            "response": _redact(response),
            "error": error,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc),
        })

    def _send(self, endpoint: str, request: Callable[[], httpx.Response], params: dict):
        started_at = datetime.now(timezone.utc)

        try:
            response = request()
            body = response.json()
        except (httpx.HTTPError, ValueError) as error:
            self._log(endpoint, params, started_at, error=f"{type(error).__name__}: {error}")
            raise KrakenTransportError(endpoint, str(error) or type(error).__name__) from error

        errors = body.get("error") or []
        self._log(endpoint, params, started_at, response.status_code, body.get("result"), ", ".join(errors) or None)

        if errors:
            raise KrakenError(endpoint, errors)

        return body.get("result")

    def _with_retries(self, call: Callable[[], dict], retry: bool):
        attempts = config.QUERY_RETRIES + 1 if retry else 1

        for attempt in range(attempts):
            try:
                return call()
            except KrakenTransportError:
                if attempt == attempts - 1:
                    raise
            except KrakenError as error:
                if error.kind != KIND_TEMPORARY or attempt == attempts - 1:
                    raise
            self._sleep(config.RETRY_BASE_SECONDS * 2 ** attempt)

    def public(self, method: str, params: dict | None = None):
        params = params or {}
        url = f"{self._base_url}/0/public/{method}"
        return self._with_retries(
            lambda: self._send(method, lambda: self._http.get(url, params=params), params),
            retry=True,
        )

    def private(self, method: str, params: dict | None = None, retry: bool = True):
        if not self._api_key or not self._api_secret:
            raise RuntimeError("This client has no API key.")

        params = params or {}
        url_path = f"/0/private/{method}"

        def call():
            # A fresh nonce per attempt: a nonce may never be reused (6.4.3).
            nonce = self._nonce.next()
            post_data = urllib.parse.urlencode({"nonce": nonce, **params})
            headers = {
                "API-Key": self._api_key,
                "API-Sign": sign_request(url_path, nonce, post_data, self._api_secret),
                "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            }
            return self._send(
                method,
                lambda: self._http.post(self._base_url + url_path, content=post_data, headers=headers),
                params,
            )

        return self._with_retries(call, retry)

    def asset_pairs(self) -> dict:
        return self.public("AssetPairs")

    def ticker(self, altname: str) -> dict:
        result = self.public("Ticker", {"pair": altname})
        return next(iter(result.values()))

    def balance(self) -> dict:
        return self.private("Balance")

    def balance_ex(self) -> dict:
        # Balance per asset with the part reserved by open orders (hold_trade).
        return self.private("BalanceEx")

    def system_status(self) -> str:
        # "online", "maintenance", "cancel_only" or "post_only" (6.4.3).
        return str(self.public("SystemStatus").get("status", ""))

    def trade_volume(self, altname: str) -> dict:
        return self.private("TradeVolume", {"pair": altname})

    def open_orders(self, cl_ord_id: str | None = None) -> dict:
        params = {"trades": "true"}
        if cl_ord_id:
            params["cl_ord_id"] = cl_ord_id
        return self.private("OpenOrders", params)

    def closed_orders(self, cl_ord_id: str | None = None) -> dict:
        params = {"trades": "true"}
        if cl_ord_id:
            params["cl_ord_id"] = cl_ord_id
        return self.private("ClosedOrders", params)

    def closed_orders_since(self, start: int, offset: int = 0) -> dict:
        # Closed orders from `start` (unix time), 50 per page (6.4.4, check 2).
        return self.private("ClosedOrders", {"trades": "true", "start": str(int(start)), "ofs": str(int(offset))})

    def query_orders(self, txid: str) -> dict:
        return self.private("QueryOrders", {"txid": txid, "trades": "true"})

    def query_trades(self, trade_ids: list[str]) -> dict:
        return self.private("QueryTrades", {"txid": ",".join(trade_ids)})

    def websocket_token(self) -> dict:
        return self.private("GetWebSocketsToken")

    def withdraw_info(self, asset: str, key: str, amount: str) -> dict:
        return self.private("WithdrawInfo", {"asset": asset, "key": key, "amount": amount})

    def cancel_order(self, cl_ord_id: str) -> dict:
        return self.private("CancelOrder", {"cl_ord_id": cl_ord_id}, retry=False)

    def open_positions(self) -> dict:
        # Open spot margin positions, e.g. the shorts of the live sessions (6.2.2).
        return self.private("OpenPositions")

    def trade_balance(self, asset: str | None = None) -> dict:
        # Equity, free margin (mf) and margin level (ml) of the account (6.2.2).
        return self.private("TradeBalance", {"asset": asset} if asset else {})

    def add_order(
        self, altname: str, side: str, volume: str, cl_ord_id: str, validate: bool, deadline: str | None = None,
        leverage: int | None = None, reduce_only: bool = False,
    ) -> dict:
        # Market order, fee in the quote currency so the position equals
        # vol_exec (6.4.2). Never retried automatically (ATN-11). With
        # leverage it is a spot margin order: a sell opens a short, a buy
        # with reduce_only closes it (6.2.2).
        if not validate and not config.live_trading_enabled():
            raise LiveTradingDisabledError("LIVE_TRADING_ENABLED is off: orders can only be validated.")

        params = {
            "ordertype": "market",
            "type": side,
            "volume": volume,
            "pair": altname,
            "cl_ord_id": cl_ord_id,
            "oflags": "fciq",
        }
        if leverage:
            params["leverage"] = str(int(leverage))
        if reduce_only:
            params["reduce_only"] = "true"
        if validate:
            params["validate"] = "true"
        if deadline:
            params["deadline"] = deadline

        return self.private("AddOrder", params, retry=False)
