# The equity curve of a session replays every order with an executed part.
# A live order that Kraken cancels or expires after a partial fill keeps
# that part, so it must count in the curve and in the costs.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import unittest
from datetime import datetime, timedelta, timezone

from modules.execution import order_limits
from modules.trading.services.analytics import SessionAnalytics, executed_quantity

START = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


class FakeMarketData:
    def get_market_data_one_currency(self, crypto, timeframe, start_date, end_date):
        # Hourly candles with a close of 100, then 110 from the third candle.
        return [
            {"timestamp": START + timedelta(hours=i), "close": 100.0 if i < 2 else 110.0}
            for i in range(5)
        ]

    def get_currencies(self):
        return [{"id": 1, "symbol": "BTC/EUR", "base_asset": "BTC", "quote_asset": "EUR"}]


def order(status, quantity, filled_quantity, fee=0.0):
    return {
        "id": 1, "instrument_id": 1, "side": "buy", "status": status, "quantity": quantity,
        "filled_quantity": filled_quantity, "fill_price": 100.0, "reference_price": 100.0,
        "fee": fee, "slippage": 0.0, "candle_timestamp": START + timedelta(hours=1), "signal": "buy",
    }


class PartialFillEquityTests(unittest.TestCase):
    def setUp(self):
        # The instrument rows are cached per process; keep this fake out of
        # the other tests.
        order_limits.clear_cache()
        self.addCleanup(order_limits.clear_cache)
        self.analytics = SessionAnalytics(repository=None, market_data_repository=FakeMarketData())
        self.session = {
            "id": 1, "instrument_id": 1, "timeframe": "1h", "principle": "rule_based",
            "initial_capital": 1000.0, "created_at": START, "stopped_at": START + timedelta(hours=5),
        }

    def test_executed_quantity(self):
        self.assertEqual(executed_quantity(order("filled", 2.0, 0.0)), 2.0)
        self.assertEqual(executed_quantity(order("filled", 2.0, 2.0)), 2.0)
        self.assertEqual(executed_quantity(order("canceled", 2.0, 0.5)), 0.5)
        self.assertEqual(executed_quantity(order("expired", 2.0, 0.0)), 0.0)
        self.assertEqual(executed_quantity(order("rejected", 2.0, 0.0)), 0.0)

    def test_order_canceled_after_a_partial_fill_counts_in_the_equity_curve(self):
        # 0.5 of 2.0 bought at 100; the price rises to 110: equity + 5.
        curve = self.analytics.build_equity_curve(self.session, [order("canceled", 2.0, 0.5, fee=0.4)])
        self.assertAlmostEqual(curve[-1]["equity"], 1000.0 + 0.5 * 10.0 - 0.4)
        self.assertTrue(curve[-1]["has_open_position"])

    def test_partial_fill_fees_count_in_the_costs(self):
        orders = [order("canceled", 2.0, 0.5, fee=0.4)]
        curve = self.analytics.build_equity_curve(self.session, orders)
        metrics = SessionAnalytics.calculate_metrics(self.session, curve, orders, [])
        self.assertAlmostEqual(metrics["total_fees"], 0.4)

    def test_order_without_any_fill_stays_out(self):
        curve = self.analytics.build_equity_curve(self.session, [order("expired", 2.0, 0.0, fee=0.0)])
        self.assertAlmostEqual(curve[-1]["equity"], 1000.0)
        self.assertFalse(curve[-1]["has_open_position"])


if __name__ == "__main__":
    unittest.main()
