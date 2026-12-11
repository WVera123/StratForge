# The contract test runner (testing level 2, research document 6.6.1),
# checked against the fake exchange: it may only validate orders, and it must
# report what the real Kraken answers.

import unittest
import urllib.parse
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from test_live_kraken import ASSET_PAIRS, FakeKraken, ok  # noqa: F401  (also sets up the stubs)

from modules.live_trading.contract import ContractRun  # noqa: E402

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
ACCEPTED = ok({"descr": {"order": "buy 0.00020000 XBTUSD @ market"}})


def refused(code):
    return {"error": [code]}


def params(request):
    return {k: v[0] for k, v in urllib.parse.parse_qs(request.content.decode()).items()}


class ContractRunTests(unittest.TestCase):
    def setUp(self):
        self.kraken = FakeKraken()
        self.kraken.answers["AddOrder"] = [
            ACCEPTED,                                                   # right to create orders (check_key)
            ACCEPTED,                                                   # live buy
            ACCEPTED,                                                   # live sell
            ACCEPTED,                                                   # free text id
            ACCEPTED,                                                   # too many decimals
            refused("EOrder:Order minimum not met"),                    # below minimum
            refused("EGeneral:Invalid arguments:deadline"),             # deadline in the past
            refused("EGeneral:Invalid arguments:cl_ord_id"),            # invalid client id
            ok({"descr": {"order": "sell 0.00020000 XBTUSD @ market with 2:1 leverage"}}),  # margin short
            refused("EOrder:Insufficient margin"),                     # margin close without a short
        ]

    def run_contract(self):
        run = ContractRun(self.kraken.client(), "BTC/USD", Decimal("10"), clock=lambda: NOW)
        return run, {check.name: check for check in run.run()}

    def test_all_checks_pass_when_kraken_answers_as_expected(self):
        run, checks = self.run_contract()
        self.assertEqual([name for name, check in checks.items() if not check.passed], [])
        self.assertTrue(run.passed)
        self.assertEqual(len(checks), 21)

    def test_orders_are_only_validated(self):
        self.run_contract()
        orders = [params(request) for request in self.kraken.calls("AddOrder")]
        self.assertEqual(len(orders), 10)
        self.assertTrue(all(order["validate"] == "true" for order in orders))

    def test_live_order_is_built_like_the_worker_builds_it(self):
        self.run_contract()
        buy = params(self.kraken.calls("AddOrder")[1])
        uuid.UUID(buy["cl_ord_id"])
        self.assertEqual(buy["oflags"], "fciq")
        self.assertEqual(buy["ordertype"], "market")
        self.assertEqual(buy["deadline"], "2026-12-10T12:00:30.000Z")
        self.assertEqual(buy["volume"], "0.00020000")

    def test_margin_orders_are_built_like_the_worker_builds_them(self):
        # Research document 6.2.2: a short is a sell with leverage 2, closing
        # it a buy with leverage 2 and reduce_only.
        self.run_contract()
        short, close = (params(request) for request in self.kraken.calls("AddOrder")[8:10])
        self.assertEqual((short["type"], short["leverage"]), ("sell", "2"))
        self.assertNotIn("reduce_only", short)
        self.assertEqual((close["type"], close["leverage"], close["reduce_only"]), ("buy", "2", "true"))
        self.assertTrue(short["validate"] == close["validate"] == "true")

    def test_refused_margin_parameters_fail(self):
        self.kraken.answers["AddOrder"][9] = refused("EGeneral:Invalid arguments:reduce_only")
        _, checks = self.run_contract()
        self.assertFalse(checks["margin_close_order"].passed)

    def test_pair_without_margin_fails_the_short_check(self):
        pairs = {key: {**value, "leverage_sell": []} for key, value in ASSET_PAIRS.items()}
        self.kraken.answers["AssetPairs"] = ok(pairs)
        _, checks = self.run_contract()
        self.assertFalse(checks["margin_short_order"].passed)

    def test_cancel_is_only_sent_for_a_new_random_id(self):
        self.run_contract()
        # One from the rights check of check_key, one from the contract check.
        cancels = [params(request)["cl_ord_id"] for request in self.kraken.calls("CancelOrder")]
        self.assertEqual(len(cancels), 2)
        uuid.UUID(cancels[1])
        sent_ids = {params(request)["cl_ord_id"] for request in self.kraken.calls("AddOrder")}
        self.assertFalse(sent_ids & set(cancels))

    def test_insufficient_funds_on_a_sell_still_proves_the_format(self):
        self.kraken.answers["AddOrder"][2] = refused("EOrder:Insufficient funds")
        _, checks = self.run_contract()
        self.assertTrue(checks["live_sell_order"].passed)
        self.assertEqual(checks["live_sell_order"].codes, ["EOrder:Insufficient funds"])

    def test_accepted_expired_deadline_fails(self):
        self.kraken.answers["AddOrder"][6] = ACCEPTED
        run, checks = self.run_contract()
        self.assertFalse(checks["deadline_in_the_past"].passed)
        self.assertFalse(run.passed)

    def test_key_that_can_withdraw_fails(self):
        self.kraken.answers["WithdrawInfo"] = ok({"method": "Bitcoin", "limit": "1", "fee": "0.0001"})
        _, checks = self.run_contract()
        self.assertFalse(checks["key_rights"].passed)

    def test_rejected_live_order_fails_and_shows_the_code(self):
        self.kraken.answers["AddOrder"][1] = refused("EGeneral:Invalid arguments:volume")
        _, checks = self.run_contract()
        self.assertFalse(checks["live_buy_order"].passed)
        self.assertEqual(checks["live_buy_order"].codes, ["EGeneral:Invalid arguments:volume"])


if __name__ == "__main__":
    unittest.main()
