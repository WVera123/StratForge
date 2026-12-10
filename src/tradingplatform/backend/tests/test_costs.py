# Tests for the cost breakdown shown with backtests and paper trading (RISK-17).
#
# Run from src/tradingplatform/backend:
#     python -m unittest tests.test_costs -v

import sys
import types
import unittest

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

from modules.execution.costs import (  # noqa: E402
    DEFAULT_MAKER_FEE_PERCENT,
    DEFAULT_TAKER_FEE_PERCENT,
    cost_summary,
    maker_fee_percent,
    order_spread_cost,
    taker_fee_percent,
)
from modules.execution.models import CostModel  # noqa: E402
from modules.settings.schemas.settings import SettingsUpdate  # noqa: E402


def _summary(net_result, fees, closed_trades, **extra):
    values = dict(
        net_result=net_result,
        fees=fees,
        slippage=0.0,
        spread=0.0,
        closed_trades=closed_trades,
        initial_capital=10_000.0,
        start="2026-01-01T00:00:00Z",
        end="2027-01-01T00:00:00Z",
        taker_fee_rate=0.008,
        slippage_rate=0.0005,
    )
    values.update(extra)
    return cost_summary(**values)


class DefaultTakerFeeTest(unittest.TestCase):
    def test_missing_fee_uses_highest_tier(self):
        self.assertEqual(taker_fee_percent({}), DEFAULT_TAKER_FEE_PERCENT)
        self.assertAlmostEqual(CostModel.from_settings({}).taker_fee_rate, 0.008)
        self.assertEqual(SettingsUpdate().takerFee, 0.8)

    def test_missing_maker_fee_uses_highest_tier(self):
        self.assertEqual(maker_fee_percent({}), DEFAULT_MAKER_FEE_PERCENT)
        self.assertEqual(SettingsUpdate().makerFee, 0.4)
        self.assertEqual(maker_fee_percent({"maker_fee": 0}, "maker_fee"), 0.0)

    def test_explicit_zero_is_kept(self):
        self.assertEqual(taker_fee_percent({"taker_fee": 0}, "taker_fee"), 0.0)
        self.assertEqual(CostModel.from_settings({"takerFee": 0}).taker_fee_rate, 0.0)


class CostSummaryTest(unittest.TestCase):
    def test_gross_is_net_plus_costs(self):
        trades = [{"entry_price": 100.0, "quantity": 10.0}] * 4
        result = _summary(net_result=200.0, fees=40.0, closed_trades=trades, slippage=10.0, spread=6.0)

        self.assertAlmostEqual(result["total_costs"], 56.0)
        self.assertAlmostEqual(result["gross_result"], 256.0)
        self.assertAlmostEqual(result["avg_gross_per_trade"], 64.0)
        self.assertAlmostEqual(result["avg_cost_per_trade"], 14.0)
        self.assertAlmostEqual(result["avg_gross_per_trade_percentage"], 6.4)
        self.assertAlmostEqual(result["round_trip_cost_percentage"], 1.4)
        self.assertFalse(result["warning"])

    def test_costs_per_year(self):
        trades = [{"entry_price": 100.0, "quantity": 10.0}] * 6
        result = _summary(
            net_result=0.0, fees=60.0, closed_trades=trades,
            start="2026-01-01T00:00:00Z", end="2026-07-02T12:00:00Z",
        )
        self.assertAlmostEqual(result["round_trips_per_year"], 12.0, places=6)
        self.assertAlmostEqual(result["costs_per_year"], 120.0, places=6)
        self.assertAlmostEqual(result["costs_per_year_percentage"], 1.2, places=6)

    def test_warning_below_twice_the_costs(self):
        trades = [{"entry_price": 100.0, "quantity": 10.0}] * 2
        result = _summary(net_result=10.0, fees=20.0, closed_trades=trades)
        self.assertAlmostEqual(result["gross_result"], 30.0)
        self.assertTrue(result["warning"])

    def test_no_trades_no_warning(self):
        result = _summary(net_result=0.0, fees=0.0, closed_trades=[])
        self.assertFalse(result["warning"])
        self.assertIsNone(result["avg_gross_per_trade"])
        self.assertAlmostEqual(result["expected_round_trip_cost_percentage"], 1.7)


class OrderSpreadCostTest(unittest.TestCase):
    def test_buy_at_ask_pays_half_spread(self):
        order = {
            "side": "buy", "quantity": 2.0, "fill_price": 101.1, "slippage": 0.2,
            "bid": 99.0, "ask": 101.0, "price_source": "ask", "reference_price": 100.0,
        }
        self.assertAlmostEqual(order_spread_cost(order), 2.0)

    def test_candle_price_has_no_spread(self):
        order = {"side": "sell", "quantity": 1.0, "fill_price": 100.0, "price_source": "candle"}
        self.assertEqual(order_spread_cost(order), 0.0)


if __name__ == "__main__":
    unittest.main()
