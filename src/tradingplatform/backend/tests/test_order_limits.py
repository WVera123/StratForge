# Tests for the exchange minimum order rules (research document 6.2.3):
# an order below Kraken's minimum quantity or minimum order value is never
# placed, in the backtest and in trading sessions, and a trading session
# whose orders would always be too small is refused at the start.
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v

import sys
import types
import unittest
from datetime import datetime, timezone

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

from modules.execution import order_limits  # noqa: E402
from modules.execution.models import CostModel  # noqa: E402
from modules.execution.order_limits import OrderLimits, limits_for_symbol, resolve_order_limits  # noqa: E402
from modules.execution.portfolio import Portfolio  # noqa: E402
from modules.trading.services.execution_service import SessionExecutionService  # noqa: E402
from modules.trading.services.session_service import TradingSessionService  # noqa: E402
from modules.strategy.schemas.strategy import StrategyPrinciple  # noqa: E402

NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)
SOL = OrderLimits(min_quantity=0.05, min_cost=0.5, quantity_decimals=8)


def open_long(capital, price, limits, allocation=1.0):
    portfolio = Portfolio(capital, is_spot=True)
    costs = CostModel().with_order_limits({1: limits})
    fills, _ = portfolio.rebalance(
        instrument_id=1, target=1, reference_price=price, timestamp=NOW,
        signal="buy", costs=costs, allocation_fraction=allocation,
    )
    return portfolio, fills


class OrderLimitsTests(unittest.TestCase):
    def setUp(self):
        order_limits.clear_cache()

    def test_quantity_is_rounded_down_to_the_lot_decimals(self):
        self.assertEqual(OrderLimits(quantity_decimals=4).round_quantity(0.123456), 0.1234)

    def test_minimum_value_is_the_larger_of_both_minimums(self):
        self.assertAlmostEqual(SOL.minimum_value(150.0), 7.5)
        self.assertAlmostEqual(SOL.minimum_value(5.0), 0.5)

    def test_known_pairs_and_unknown_pair(self):
        self.assertEqual(limits_for_symbol("XBT/EUR").min_cost, 0.45)
        self.assertEqual(limits_for_symbol("SOL/USD").min_quantity, 0.05)
        self.assertEqual(limits_for_symbol("DOGE/USD").min_cost, 0.5)

    def test_instrument_ids_are_resolved_through_their_symbol(self):
        limits = resolve_order_limits([1, 2], lambda: [{"id": 1, "symbol": "BTC/USD"}, {"id": 2, "symbol": "ETH/EUR"}])
        self.assertEqual(limits[1].min_quantity, 0.00006)
        self.assertEqual(limits[2].min_cost, 0.45)

    def test_base_and_quote_asset_decide_the_pair(self):
        rows = [
            {"id": 1, "symbol": "BTC", "base_asset": "BTC", "quote_asset": "USD"},
            {"id": 4, "symbol": "BTC/EUR", "base_asset": "BTC", "quote_asset": "EUR"},
        ]
        limits = resolve_order_limits([1, 4], lambda: rows)
        self.assertEqual(limits[1].min_cost, 0.5)
        self.assertEqual(limits[1].min_quantity, 0.00006)
        self.assertEqual(limits[4].min_cost, 0.45)

    def test_quote_asset_of_an_instrument(self):
        rows = lambda: [  # noqa: E731
            {"id": 1, "symbol": "BTC/USD", "base_asset": "BTC", "quote_asset": "USD"},
            {"id": 4, "symbol": "BTC/EUR", "base_asset": "BTC", "quote_asset": "EUR"},
        ]
        self.assertEqual(order_limits.quote_asset_for(4, rows), "EUR")
        self.assertEqual(order_limits.quote_asset_for(1, rows), "USD")
        self.assertEqual(order_limits.quote_asset_for(None, rows), "USD")

    def test_pairs_trading_needs_one_quote_currency(self):
        rows = lambda: [  # noqa: E731
            {"id": 1, "symbol": "BTC/USD", "base_asset": "BTC", "quote_asset": "USD"},
            {"id": 2, "symbol": "ETH/USD", "base_asset": "ETH", "quote_asset": "USD"},
            {"id": 4, "symbol": "BTC/EUR", "base_asset": "BTC", "quote_asset": "EUR"},
        ]
        self.assertEqual(order_limits.check_same_quote([1, 2], rows), "USD")
        with self.assertRaises(ValueError):
            order_limits.check_same_quote([2, 4], rows)


class PortfolioMinimumOrderTests(unittest.TestCase):
    def test_order_below_minimum_value_is_not_placed(self):
        portfolio, fills = open_long(capital=0.40, price=1.0, limits=SOL)
        self.assertEqual(fills, [])
        self.assertEqual(portfolio.position(1).direction, 0)
        self.assertEqual(portfolio.skipped_orders, 1)
        self.assertAlmostEqual(portfolio.cash, 0.40)

    def test_order_below_minimum_quantity_is_not_placed(self):
        # 5 USD buys 0.033 SOL at 150 USD: above the 0.50 minimum value, below 0.05 SOL.
        _, fills = open_long(capital=5.0, price=150.0, limits=SOL)
        self.assertEqual(fills, [])

    def test_order_at_or_above_both_minimums_is_placed(self):
        portfolio, fills = open_long(capital=10.0, price=150.0, limits=SOL)
        self.assertEqual(len(fills), 1)
        self.assertGreaterEqual(fills[0].quantity, SOL.min_quantity)
        self.assertGreaterEqual(fills[0].quantity * fills[0].price, SOL.min_cost)
        self.assertEqual(portfolio.skipped_orders, 0)

    def test_without_limits_nothing_changes(self):
        _, fills = open_long(capital=0.01, price=1.0, limits=OrderLimits())
        self.assertEqual(len(fills), 1)


class SkippedOrderActivityTests(unittest.TestCase):
    def setUp(self):
        order_limits.clear_cache()

    def test_skipped_order_is_logged_as_session_activity(self):
        portfolio, _ = open_long(capital=5.0, price=150.0, limits=SOL)
        self.assertEqual(portfolio.skipped_order_details[0]["side"], "buy")

        logged = []

        class Repository:
            def add_activity(self, session_id, event_type, description, conn=None):
                logged.append((session_id, event_type, description))

        service = SessionExecutionService(Repository(), currencies_fn=lambda: [{"id": 1, "symbol": "SOL/USD"}])
        service._log_skipped_orders(7, portfolio, conn=None)

        self.assertEqual(len(logged), 1)
        session_id, event_type, description = logged[0]
        self.assertEqual((session_id, event_type), (7, "order_skipped"))
        self.assertIn("SOL/USD", description)
        self.assertIn("0.05 SOL", description)


class FakeRepository:
    def __init__(self, close):
        self.close = close

    def get_latest_market_candle(self, instrument_id, timeframe):
        return {"close": self.close}


class FakeMarketData:
    def get_currencies(self):
        return [{"id": 3, "symbol": "SOL/USD"}, {"id": 1, "symbol": "BTC/USD"}]


class SessionStartTests(unittest.TestCase):
    def setUp(self):
        order_limits.clear_cache()

    def service(self, close):
        return TradingSessionService(
            repository=FakeRepository(close), strategy_repository=object(), market_data_repository=FakeMarketData(),
        )

    def test_session_with_too_small_orders_is_refused(self):
        with self.assertRaises(ValueError) as error:
            self.service(close=150.0)._check_minimum_order(
                StrategyPrinciple.RULE_BASED, {"crypto1": 3, "timeframe": "1h"},
                {"initialCapital": 5.0, "positionAllocation": 1.0},
            )
        self.assertIn("7.50", str(error.exception))

    def test_session_with_large_enough_orders_is_accepted(self):
        self.service(close=150.0)._check_minimum_order(
            StrategyPrinciple.RULE_BASED, {"crypto1": 3, "timeframe": "1h"},
            {"initialCapital": 10_000.0, "positionAllocation": 0.1},
        )

    def test_pairs_trading_checks_each_leg_with_half_the_allocation(self):
        with self.assertRaises(ValueError):
            self.service(close=150.0)._check_minimum_order(
                StrategyPrinciple.PAIRS_TRADING, {"crypto1": 1, "crypto2": 3, "timeframe": "1h"},
                {"initialCapital": 12.0, "positionAllocation": 1.0},
            )


if __name__ == "__main__":
    unittest.main()
