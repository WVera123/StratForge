# Phase 3 of the Automated Trading Proof of Concept: Kraken Trading Client,
# key encryption, the permission check when a key is linked, the worker jobs
# and the API. Kraken is replaced by a fake exchange (testing level 1,
# research document 6.6.1) and the database by in-memory stores.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import base64
import os
import sys
import types
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

os.environ.setdefault("JWT_SECRET", "test-secret-that-is-at-least-32-characters-long")
os.environ["LIVE_TRADING_ENABLED"] = "false"

import httpx  # noqa: E402

from modules.live_trading import operations  # noqa: E402
from modules.live_trading.credentials.crypto import decrypt_credentials, encrypt_credentials, generate_keypair  # noqa: E402
from modules.live_trading.credentials.service import CredentialRejected, CredentialService  # noqa: E402
from modules.live_trading.kraken import errors  # noqa: E402
from modules.live_trading.kraken.client import KrakenRestClient  # noqa: E402
from modules.live_trading.kraken.errors import KrakenError, KrakenTransportError, LiveTradingDisabledError  # noqa: E402
from modules.live_trading.kraken.pairs import PairCatalog, find_pair, minimum_problems, volume_for_amount  # noqa: E402
from modules.live_trading.kraken.permissions import check_key  # noqa: E402
from modules.live_trading.kraken.signing import NonceCounter, sign_request  # noqa: E402
from modules.live_trading.worker import JOB_FEES, JOB_START_INFO, JOB_VALIDATE_ORDER, JobRunner  # noqa: E402

API_KEY = "test-api-key-ABCD"
API_SECRET = base64.b64encode(b"x" * 64).decode()
PRIVATE_PEM, PUBLIC_PEM = generate_keypair()

ASSET_PAIRS = {
    "XXBTZUSD": {
        "altname": "XBTUSD", "wsname": "XBT/USD", "ordermin": "0.00005", "costmin": "0.5",
        "lot_decimals": 8, "cost_decimals": 5, "pair_decimals": 1, "status": "online",
        "base": "XXBT", "quote": "ZUSD", "leverage_sell": [2, 3, 4, 5],
    },
    "XETHZUSD": {
        "altname": "ETHUSD", "wsname": "ETH/USD", "ordermin": "0.002", "costmin": "0.5",
        "lot_decimals": 8, "cost_decimals": 5, "pair_decimals": 2, "status": "online",
        "base": "XETH", "quote": "ZUSD", "leverage_sell": [2, 3, 4, 5],
    },
}

DENIED = {"error": ["EGeneral:Permission denied"]}


def ok(result):
    return {"error": [], "result": result}


class FakeKraken:
    # Answers per endpoint; a list is used up one answer per call.
    def __init__(self, **overrides):
        self.requests = []
        self.answers = {
            "AssetPairs": ok(ASSET_PAIRS),
            "Ticker": ok({"XXBTZUSD": {"a": ["50000.0", "1", "1"], "b": ["49990.0", "1", "1"]}}),
            "Balance": ok({"ZUSD": "100.0"}),
            "BalanceEx": ok({"ZUSD": {"balance": "1000.0", "hold_trade": "0"},
                             "XXBT": {"balance": "1.0", "hold_trade": "0"}}),
            "SystemStatus": ok({"status": "online", "timestamp": "2026-12-10T12:00:00Z"}),
            "WithdrawInfo": DENIED,
            "OpenOrders": ok({"open": {}}),
            "ClosedOrders": ok({"closed": {}, "count": 0}),
            "AddOrder": ok({"descr": {"order": "buy 0.00020000 XBTUSD @ market"}}),
            "CancelOrder": {"error": ["EOrder:Unknown order"]},
            "GetWebSocketsToken": ok({"token": "secret-ws-token", "expires": 900}),
            "OpenPositions": ok({}),
            "TradeBalance": ok({"eb": "1000.0", "tb": "1000.0", "m": "0", "n": "0", "e": "1000.0",
                                "mf": "1000.0"}),
            "TradeVolume": ok({
                "currency": "ZUSD", "volume": "120.5",
                "fees": {"XXBTZUSD": {"fee": "0.4000"}}, "fees_maker": {"XXBTZUSD": {"fee": "0.2500"}},
            }),
        }
        self.answers.update(overrides)

    def handler(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        self.requests.append(request)
        answer = self.answers[method]
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(200, json=answer)

    def calls(self, method: str) -> list[httpx.Request]:
        return [r for r in self.requests if r.url.path.endswith("/" + method)]

    def client(self, api_key=API_KEY, api_secret=API_SECRET, nonce=None, api_log=None):
        return KrakenRestClient(
            api_key=api_key, api_secret=api_secret, nonce=nonce, api_log=api_log,
            http=httpx.Client(transport=httpx.MockTransport(self.handler)),
            sleep=lambda _: None, base_url="https://kraken.test",
        )


class SigningTests(unittest.TestCase):
    def test_matches_kraken_documentation_example(self):
        signature = sign_request(
            "/0/private/AddOrder",
            "1616492376594",
            "nonce=1616492376594&ordertype=limit&pair=XBTUSD&price=37500&type=buy&volume=1.25",
            "kQH5HW/8p1uGOVjbgWA7FunAmGO8lsSUXNsu3eow76sz84Q18fWxnyRzBHCd3pd5nE9qa99HAZtuZuj6F1huXg==",
        )
        self.assertEqual(
            signature,
            "4/dpxb3iT4tp/ZCVEwSnEsLxx0bqyhLpdfOpc6fn7OR8+UClSV5n9E6aSS8MPtnRfp32bAb0nmbRn6H8ndwLUQ==",
        )

    def test_nonce_keeps_rising_when_the_clock_stands_still_or_goes_back(self):
        times = iter([1000.0, 1000.0, 999.0, 1000.5])
        counter = NonceCounter(clock=lambda: next(times))
        nonces = [int(counter.next()) for _ in range(4)]
        self.assertEqual(nonces, [1000000, 1000001, 1000002, 1000500])


class ErrorTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(errors.classify("EAPI:Invalid key"), errors.KIND_KEY)
        self.assertEqual(errors.classify("EService:Unavailable"), errors.KIND_TEMPORARY)
        self.assertEqual(errors.classify("EOrder:Insufficient funds"), errors.KIND_REJECTED)
        self.assertEqual(errors.classify("EGeneral:Invalid arguments:volume"), errors.KIND_REJECTED)
        self.assertEqual(errors.classify("EAPI:Invalid nonce"), errors.KIND_NONCE)
        self.assertEqual(errors.classify("EAPI:Rate limit exceeded"), errors.KIND_RATE_LIMIT)
        self.assertEqual(errors.classify("EWhatever:New"), errors.KIND_UNKNOWN)


class CryptoTests(unittest.TestCase):
    def test_round_trip(self):
        blob = encrypt_credentials(PUBLIC_PEM, API_KEY, API_SECRET)
        self.assertNotIn(API_SECRET, blob)
        self.assertEqual(decrypt_credentials(PRIVATE_PEM, blob), (API_KEY, API_SECRET))

    def test_other_private_key_can_not_decrypt(self):
        other_private, _ = generate_keypair()
        blob = encrypt_credentials(PUBLIC_PEM, API_KEY, API_SECRET)
        with self.assertRaises(Exception):
            decrypt_credentials(other_private, blob)

    def test_tampered_blob_is_refused(self):
        raw = bytearray(base64.b64decode(encrypt_credentials(PUBLIC_PEM, API_KEY, API_SECRET)))
        raw[-1] ^= 1
        with self.assertRaises(Exception):
            decrypt_credentials(PRIVATE_PEM, base64.b64encode(bytes(raw)).decode())


class ClientTests(unittest.TestCase):
    def test_private_request_is_signed_and_log_holds_no_secrets(self):
        kraken, log = FakeKraken(), []
        client = kraken.client(api_log=log.append)

        client.websocket_token()

        request = kraken.requests[0]
        body = request.content.decode()
        nonce = urllib.parse.parse_qs(body)["nonce"][0]
        self.assertEqual(request.headers["API-Key"], API_KEY)
        self.assertEqual(
            request.headers["API-Sign"],
            sign_request("/0/private/GetWebSocketsToken", nonce, body, API_SECRET),
        )
        logged = repr(log)
        self.assertNotIn(API_KEY, logged)
        self.assertNotIn(API_SECRET, logged)
        self.assertNotIn(request.headers["API-Sign"], logged)
        self.assertNotIn("secret-ws-token", logged)

    def test_query_is_retried_on_temporary_error_with_new_nonce(self):
        kraken = FakeKraken(Balance=[{"error": ["EService:Unavailable"]}, ok({"ZUSD": "1"})])
        self.assertEqual(kraken.client().balance(), {"ZUSD": "1"})
        nonces = [urllib.parse.parse_qs(r.content.decode())["nonce"][0] for r in kraken.calls("Balance")]
        self.assertEqual(len(nonces), 2)
        self.assertNotEqual(nonces[0], nonces[1])

    def test_definitive_error_is_not_retried(self):
        kraken = FakeKraken(Balance={"error": ["EAPI:Invalid key"]})
        with self.assertRaises(KrakenError) as raised:
            kraken.client().balance()
        self.assertEqual(raised.exception.kind, errors.KIND_KEY)
        self.assertEqual(len(kraken.calls("Balance")), 1)

    def test_add_order_is_never_retried(self):
        kraken = FakeKraken(AddOrder=[httpx.ReadTimeout("timeout"), ok({})])
        with self.assertRaises(KrakenTransportError):
            kraken.client().add_order("XBTUSD", "buy", "0.001", "abc", validate=True)
        self.assertEqual(len(kraken.calls("AddOrder")), 1)

    def test_real_order_is_refused_while_live_trading_is_off(self):
        kraken = FakeKraken()
        with self.assertRaises(LiveTradingDisabledError):
            kraken.client().add_order("XBTUSD", "buy", "0.001", "abc", validate=False)
        self.assertEqual(kraken.requests, [])

    def test_add_order_sends_validate_cl_ord_id_and_fee_in_quote(self):
        kraken = FakeKraken()
        kraken.client().add_order("XBTUSD", "buy", "0.001", "abc123", validate=True)
        params = urllib.parse.parse_qs(kraken.calls("AddOrder")[0].content.decode())
        self.assertEqual(params["validate"], ["true"])
        self.assertEqual(params["cl_ord_id"], ["abc123"])
        self.assertEqual(params["oflags"], ["fciq"])
        self.assertEqual(params["ordertype"], ["market"])


class PairTests(unittest.TestCase):
    def test_btc_symbol_matches_xbt_wsname(self):
        pair = find_pair(ASSET_PAIRS, "BTC/USD")
        self.assertEqual(pair.altname, "XBTUSD")
        self.assertEqual(pair.ordermin, Decimal("0.00005"))

    def test_unknown_pair(self):
        with self.assertRaises(ValueError):
            find_pair(ASSET_PAIRS, "DOGE/EUR")

    def test_volume_is_rounded_down_and_minimums_are_checked(self):
        pair = find_pair(ASSET_PAIRS, "BTC/USD")
        volume = volume_for_amount(Decimal("10"), Decimal("30000"), pair)
        self.assertEqual(volume, Decimal("0.00033333"))
        self.assertEqual(minimum_problems(volume, Decimal("30000"), pair), [])
        self.assertEqual(len(minimum_problems(Decimal("0.00001"), Decimal("30000"), pair)), 2)


class PermissionTests(unittest.TestCase):
    def probe(self):
        return find_pair(ASSET_PAIRS, "BTC/USD")

    def test_key_with_all_rights_and_no_withdraw_is_acceptable(self):
        result = check_key(FakeKraken().client(), self.probe())
        self.assertTrue(result.acceptable)
        self.assertFalse(result.can_withdraw)
        self.assertEqual(result.missing, [])

    def test_key_that_passes_withdraw_permission_check_can_withdraw(self):
        kraken = FakeKraken(WithdrawInfo={"error": ["EFunding:Unknown withdraw key"]})
        result = check_key(kraken.client(), self.probe())
        self.assertTrue(result.can_withdraw)
        self.assertFalse(result.acceptable)

    def test_missing_rights_are_named(self):
        kraken = FakeKraken(CancelOrder=DENIED, GetWebSocketsToken=DENIED)
        result = check_key(kraken.client(), self.probe())
        self.assertEqual(result.missing, ["Cancel & Close Orders", "Access WebSockets API"])

    def test_invalid_key(self):
        kraken = FakeKraken(Balance={"error": ["EAPI:Invalid key"]})
        result = check_key(kraken.client(), self.probe())
        self.assertFalse(result.valid)
        self.assertEqual(kraken.calls("WithdrawInfo"), [])

    def test_permission_check_never_places_an_order(self):
        kraken = FakeKraken()
        check_key(kraken.client(), self.probe())
        for request in kraken.calls("AddOrder"):
            self.assertEqual(urllib.parse.parse_qs(request.content.decode())["validate"], ["true"])


class InMemoryCredentials:
    def __init__(self):
        self.rows = {}

    def get_status(self, user_id):
        row = self.rows.get(user_id)
        return None if row is None else {k: v for k, v in row.items() if k != "encrypted_credentials"}

    def get_encrypted(self, user_id):
        row = self.rows.get(user_id)
        return None if row is None else row["encrypted_credentials"]

    def save(self, user_id, key_suffix, encrypted, permissions, now):
        self.rows[user_id] = {
            "user_id": user_id, "exchange": "kraken", "key_suffix": key_suffix,
            "encrypted_credentials": encrypted, "permissions": permissions, "linked_at": now,
        }

    def delete(self, user_id):
        return self.rows.pop(user_id, None) is not None


class InMemoryApiLog:
    def __init__(self):
        self.entries = []

    def insert(self, user_id, entry):
        self.entries.append((user_id, entry))


class InMemoryJobs:
    def __init__(self):
        self.rows = {}

    def create(self, user_id, kind, params, created_at=None):
        job_id = len(self.rows) + 1
        self.rows[job_id] = {
            "id": job_id, "user_id": user_id, "kind": kind, "params": params, "status": "queued",
            "result": None, "error": None, "created_at": created_at or datetime.now(timezone.utc),
        }
        return job_id

    def get(self, job_id, user_id):
        row = self.rows.get(job_id)
        return row if row and row["user_id"] == user_id else None

    def claim_next(self):
        for row in self.rows.values():
            if row["status"] == "queued":
                row["status"] = "running"
                return dict(row)
        return None

    def finish(self, job_id, result=None, error=None):
        self.rows[job_id].update(status="failed" if error else "done", result=result, error=error)


def fake_factory(kraken):
    def factory(api_key=None, api_secret=None, nonce=None, api_log=None):
        return kraken.client(api_key=api_key, api_secret=api_secret, nonce=nonce, api_log=api_log)
    return factory


class CredentialServiceTests(unittest.TestCase):
    def service(self, kraken):
        self.credentials, self.log = InMemoryCredentials(), InMemoryApiLog()
        return CredentialService(self.credentials, self.log, fake_factory(kraken), public_key=PUBLIC_PEM)

    def test_link_stores_only_encrypted_key_and_suffix(self):
        service = self.service(FakeKraken())
        status = service.link(7, API_KEY, API_SECRET)

        self.assertEqual(status["key_suffix"], "ABCD")
        self.assertNotIn(API_SECRET, repr(status))
        blob = self.credentials.get_encrypted(7)
        self.assertNotIn(API_SECRET, blob)
        self.assertEqual(decrypt_credentials(PRIVATE_PEM, blob), (API_KEY, API_SECRET))
        self.assertTrue(self.log.entries)
        self.assertNotIn(API_KEY, repr(self.log.entries))

    def test_key_with_withdraw_rights_is_refused_and_not_stored(self):
        service = self.service(FakeKraken(WithdrawInfo=ok({"limit": "1"})))
        with self.assertRaises(CredentialRejected):
            service.link(7, API_KEY, API_SECRET)
        self.assertEqual(self.credentials.rows, {})

    def test_key_with_missing_rights_is_refused(self):
        service = self.service(FakeKraken(OpenOrders=DENIED))
        with self.assertRaises(CredentialRejected) as raised:
            service.link(7, API_KEY, API_SECRET)
        self.assertEqual(raised.exception.missing, ["Query Open Orders & Trades"])

    def test_unlink(self):
        service = self.service(FakeKraken())
        service.link(7, API_KEY, API_SECRET)
        self.assertTrue(service.unlink(7))
        self.assertEqual(service.status(7), {"linked": False})


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.kraken = FakeKraken()
        self.jobs, self.credentials = InMemoryJobs(), InMemoryCredentials()
        self.credentials.save(7, "ABCD", encrypt_credentials(PUBLIC_PEM, API_KEY, API_SECRET), {}, None)
        self.runner = JobRunner(
            self.jobs, self.credentials, InMemoryApiLog(), PRIVATE_PEM, client_factory=fake_factory(self.kraken),
        )

    def test_fee_job(self):
        job_id = self.jobs.create(7, JOB_FEES, {"symbol": "BTC/USD"})
        self.assertTrue(self.runner.run_once())
        job = self.jobs.rows[job_id]
        self.assertEqual(job["status"], "done")
        self.assertEqual(job["result"]["taker_fee_pct"], "0.4000")
        self.assertEqual(job["result"]["round_trip_fee_pct"], "0.8000")
        self.assertEqual(self.kraken.calls("TradeVolume")[0].headers["API-Key"], API_KEY)

    def test_start_info_job_reads_the_free_quote_balance(self):
        self.kraken.answers["BalanceEx"] = ok({"ZUSD": {"balance": "1000.0", "hold_trade": "250.0"}})
        job_id = self.jobs.create(7, JOB_START_INFO, {"symbol": "BTC/USD"})
        self.runner.run_once()
        result = self.jobs.rows[job_id]["result"]
        self.assertEqual(result["taker_fee_pct"], "0.4000")
        self.assertEqual(result["quote_asset"], "ZUSD")
        self.assertEqual(float(result["available_quote"]), 750.0)

    def test_validate_job_sends_validate_only(self):
        job_id = self.jobs.create(7, JOB_VALIDATE_ORDER, {"symbol": "BTC/USD", "side": "buy", "amount_quote": "10"})
        self.runner.run_once()
        result = self.jobs.rows[job_id]["result"]
        self.assertTrue(result["valid"])
        self.assertEqual(result["volume"], "0.00020000")
        params = urllib.parse.parse_qs(self.kraken.calls("AddOrder")[0].content.decode())
        self.assertEqual(params["validate"], ["true"])

    def test_order_below_minimum_is_not_sent(self):
        job_id = self.jobs.create(7, JOB_VALIDATE_ORDER, {"symbol": "BTC/USD", "side": "buy", "amount_quote": "0.1"})
        self.runner.run_once()
        self.assertFalse(self.jobs.rows[job_id]["result"]["valid"])
        self.assertEqual(self.kraken.calls("AddOrder"), [])

    def test_rejection_by_kraken_is_a_result_not_a_crash(self):
        self.kraken.answers["AddOrder"] = {"error": ["EOrder:Insufficient funds"]}
        job_id = self.jobs.create(7, JOB_VALIDATE_ORDER, {"symbol": "BTC/USD", "side": "buy", "amount_quote": "10"})
        self.runner.run_once()
        result = self.jobs.rows[job_id]["result"]
        self.assertFalse(result["valid"])
        self.assertEqual(result["problems"], ["EOrder:Insufficient funds"])

    def test_expired_job_is_not_run(self):
        old = datetime.now(timezone.utc) - timedelta(minutes=5)
        job_id = self.jobs.create(7, JOB_FEES, {"symbol": "BTC/USD"}, created_at=old)
        self.runner.run_once()
        self.assertEqual(self.jobs.rows[job_id]["status"], "failed")
        self.assertEqual(self.kraken.calls("TradeVolume"), [])

    def test_job_for_user_without_key_fails(self):
        job_id = self.jobs.create(8, JOB_FEES, {"symbol": "BTC/USD"})
        self.runner.run_once()
        self.assertEqual(self.jobs.rows[job_id]["status"], "failed")

    def test_nonce_counter_is_kept_per_user(self):
        self.jobs.create(7, JOB_FEES, {"symbol": "BTC/USD"})
        self.jobs.create(7, JOB_FEES, {"symbol": "BTC/USD"})
        self.runner.run_once()
        self.runner.run_once()
        nonces = [int(urllib.parse.parse_qs(r.content.decode())["nonce"][0]) for r in self.kraken.calls("TradeVolume")]
        self.assertLess(nonces[0], nonces[1])


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from fastapi import FastAPI

        from api.routers import LiveTradingRouter as api
        from modules.auth.services.token_service import create_access_token

        app = FastAPI()
        app.include_router(api.router)
        cls.api = api
        cls.create_access_token = staticmethod(create_access_token)
        cls.client = TestClient(app)

    def setUp(self):
        self.kraken = FakeKraken()
        self.credentials = InMemoryCredentials()
        self.api.credential_service = CredentialService(
            self.credentials, InMemoryApiLog(), fake_factory(self.kraken), public_key=PUBLIC_PEM,
        )

    def headers(self, mfa_minutes_ago):
        now = datetime.now(timezone.utc)
        token = self.create_access_token(7, now, mfa_at=now - timedelta(minutes=mfa_minutes_ago))
        return {"Authorization": f"Bearer {token}"}

    def test_linking_requires_recent_2fa(self):
        response = self.client.post(
            "/live-trading/account", json={"api_key": API_KEY, "api_secret": API_SECRET}, headers=self.headers(30),
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "step_up_required")
        self.assertEqual(self.credentials.rows, {})

    def test_link_and_status_never_return_the_secret(self):
        response = self.client.post(
            "/live-trading/account", json={"api_key": API_KEY, "api_secret": API_SECRET}, headers=self.headers(1),
        )
        self.assertEqual(response.status_code, 200, response.text)
        status_response = self.client.get("/live-trading/account", headers=self.headers(30))
        for body in (response.text, status_response.text):
            self.assertNotIn(API_SECRET, body)
            self.assertNotIn(API_KEY, body)
        self.assertEqual(status_response.json()["key_suffix"], "ABCD")

    def test_withdraw_key_gives_400(self):
        self.kraken.answers["WithdrawInfo"] = ok({"limit": "1"})
        response = self.client.post(
            "/live-trading/account", json={"api_key": API_KEY, "api_secret": API_SECRET}, headers=self.headers(1),
        )
        self.assertEqual(response.status_code, 400)

    def test_fees_without_linked_account_gives_409(self):
        self.assertEqual(self.client.get("/live-trading/fees", headers=self.headers(1)).status_code, 409)

    def test_not_logged_in(self):
        self.assertEqual(self.client.get("/live-trading/account").status_code, 401)


if __name__ == "__main__":
    unittest.main()
