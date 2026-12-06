# Tests for the shared execution core (backtest + paper trading).
#
# Run from src/tradingplatform/backend:
#     python -m unittest discover -s tests -v
#
# No database is needed: the database module is replaced by a stub.

import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

if "database" not in sys.modules:
    stub = types.ModuleType("database")
    stub.engine = None
    sys.modules["database"] = stub

from modules.backtest.services.backtest_service import BacktestService  # noqa: E402
from modules.execution.backtester import EventDrivenBacktester  # noqa: E402
from modules.execution.fill_model import make_fill  # noqa: E402
from modules.execution.models import CostModel, Fill, Quote  # noqa: E402
from modules.execution.portfolio import Portfolio  # noqa: E402
from modules.execution.signals import pair_frame, run_strategy, target_states  # noqa: E402
from modules.strategy.schemas.strategy import StrategyPrinciple  # noqa: E402
from strategies.strategy_factory import StrategyFactory  # noqa: E402

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def candles(closes, start=T0, step=timedelta(hours=1), seed=0):
    rng = np.random.default_rng(seed)
    closes = np.asarray(closes, dtype=float)
    opens = np.concatenate([[closes[0]], closes[:-1]]) * (1 + rng.normal(0, 0.0005, len(closes)))
    return pd.DataFrame({
        "timestamp": pd.date_range(start, periods=len(closes), freq=pd.Timedelta(step)),
        "open": opens,
        "high": np.maximum(opens, closes) * 1.001,
        "low": np.minimum(opens, closes) * 0.999,
        "close": closes,
        "volume": 1.0,
    })


def random_walk(n, seed=1, start=100.0):
    rng = np.random.default_rng(seed)
    return start * np.exp(np.cumsum(rng.normal(0, 0.01, n)))


STRATEGY_CASES = {
    StrategyPrinciple.TREND_FOLLOWING: {"use_moving_averages": True, "short_ma_period": 10, "long_ma_period": 30},
    StrategyPrinciple.MEAN_REVERSION: {"use_bollinger": True},
}


class FillModelTests(unittest.TestCase):
    def test_buy_uses_ask_and_sell_uses_bid(self):
        quote = Quote(bid=99.0, ask=101.0)
        costs = CostModel(taker_fee_rate=0.001, slippage_rate=0.0005)

        buy = make_fill(instrument_id=1, side="buy", quantity=2, reference_price=100,
                        quote=quote, costs=costs, timestamp=T0, signal="long")
        sell = make_fill(instrument_id=1, side="sell", quantity=2, reference_price=100,
                         quote=quote, costs=costs, timestamp=T0, signal="exit")

        self.assertEqual(buy.price_source, "ask")
        self.assertAlmostEqual(buy.price, 101.0 * 1.0005)
        self.assertEqual(sell.price_source, "bid")
        self.assertAlmostEqual(sell.price, 99.0 * 0.9995)
        self.assertAlmostEqual(buy.fee, buy.price * 2 * 0.001)
        self.assertAlmostEqual(buy.spread_cost, 1.0 * 2)  # ask - mid

    def test_without_quote_the_candle_price_is_used(self):
        fill = make_fill(instrument_id=1, side="buy", quantity=1, reference_price=100,
                         quote=None, costs=CostModel(0, 0.001), timestamp=T0, signal="long")
        self.assertEqual(fill.price_source, "candle")
        self.assertAlmostEqual(fill.price, 100.1)


class PortfolioTests(unittest.TestCase):
    def test_spot_round_trip(self):
        portfolio = Portfolio(1000, is_spot=True)
        costs = CostModel(taker_fee_rate=0.001)
        portfolio.rebalance(instrument_id=1, target=1, reference_price=100, timestamp=T0,
                            signal="buy", costs=costs, allocation_fraction=1.0)
        # Cash covers quantity * price + fee exactly.
        self.assertGreaterEqual(portfolio.cash, -1e-9)
        _, trades = portfolio.rebalance(instrument_id=1, target=0, reference_price=110,
                                        timestamp=T0, signal="sell", costs=costs, allocation_fraction=1.0)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(portfolio.equity(), 1000 + trades[0]["net_pnl"], places=6)

    def test_reversal_closes_then_opens(self):
        portfolio = Portfolio(1000)
        costs = CostModel()
        portfolio.rebalance(instrument_id=1, target=1, reference_price=100, timestamp=T0,
                            signal="long", costs=costs, allocation_fraction=1.0)
        fills, trades = portfolio.rebalance(instrument_id=1, target=-1, reference_price=90,
                                            timestamp=T0, signal="short", costs=costs, allocation_fraction=1.0)
        self.assertEqual([f.side for f in fills], ["sell", "sell"])
        self.assertAlmostEqual(trades[0]["net_pnl"], -100.0)
        self.assertEqual(portfolio.position(1).direction, -1)

    def test_replaying_fills_reproduces_the_state(self):
        # Paper analytics replays stored fills with apply_fill; it must
        # end in the same state as the live rebalance that created them.
        live = Portfolio(1000)
        costs = CostModel(0.001, 0.0005)
        all_fills = []
        for target, price in [(1, 100), (-1, 105), (0, 98), (1, 97)]:
            fills, _ = live.rebalance(instrument_id=1, target=target, reference_price=price,
                                      timestamp=T0, signal="x", costs=costs, allocation_fraction=0.5)
            all_fills += fills
        replay = Portfolio(1000)
        for fill in all_fills:
            replay.apply_fill(fill)
        self.assertAlmostEqual(live.cash, replay.cash, places=9)
        self.assertAlmostEqual(live.position(1).quantity, replay.position(1).quantity, places=12)


class CausalityTests(unittest.TestCase):
    # The event-driven backtest reads signals from one precomputed series.
    # That is only valid if every strategy uses data up to candle t only.

    def assert_causal(self, principle, parameters, frame, cut):
        params = StrategyFactory.validate_parameters(principle, parameters)
        full, _, _ = run_strategy(principle, params, frame)
        part, _, _ = run_strategy(principle, params, frame.iloc[:cut].reset_index(drop=True))
        self.assertListEqual(list(full["signal"].iloc[:cut]), list(part["signal"]))

    def test_strategies_are_causal(self):
        frame = candles(random_walk(600))
        for principle, parameters in STRATEGY_CASES.items():
            with self.subTest(principle=principle):
                self.assert_causal(principle, parameters, frame, 400)

    def test_pairs_strategy_is_causal(self):
        b = random_walk(600, seed=3)
        a = np.exp(1.5 * np.log(b) + np.random.default_rng(4).normal(0, 0.01, 600))
        frame = pair_frame(candles(a, seed=5), candles(b, seed=6))
        self.assert_causal(StrategyPrinciple.PAIRS_TRADING, {"use_zscore": True}, frame, 400)


class EventDrivenBacktestTests(unittest.TestCase):
    def signal_frame(self, signals, closes=None):
        closes = closes if closes is not None else np.linspace(100, 110, len(signals))
        frame = candles(closes)
        frame["signal"] = signals
        return frame

    def test_order_fills_at_next_open(self):
        frame = self.signal_frame(["hold", "long", "hold", "exit_target", "hold"])
        run = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(frame)
        self.assertEqual(run.fills[0].timestamp, frame["timestamp"][2])
        self.assertAlmostEqual(run.fills[0].price, frame["open"][2])
        self.assertEqual(run.fills[1].timestamp, frame["timestamp"][4])

    def test_future_prices_do_not_change_past_trades(self):
        signals = ["hold", "long", "hold", "exit_target", "hold", "short", "hold", "hold"]
        frame = self.signal_frame(signals)
        changed = frame.copy()
        changed.loc[7:, ["open", "close"]] *= 3  # alter only candles after the 3rd fill
        base = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(frame)
        other = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(changed)
        self.assertEqual([f.price for f in base.fills[:3]], [f.price for f in other.fills[:3]])

    def test_signals_before_start_are_ignored(self):
        frame = self.signal_frame(["long", "hold", "hold", "hold", "hold"])
        run = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(
            frame, start=frame["timestamp"][2]
        )
        self.assertEqual(run.fills, [])

    def test_open_position_is_force_closed(self):
        frame = self.signal_frame(["long", "hold", "hold"])
        run = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(frame)
        self.assertEqual(run.trades[-1]["exit_reason"], "force_close")
        self.assertFalse(run.equity_curve[-1]["position_active"])

    def test_more_slippage_never_improves_the_result(self):
        principle = StrategyPrinciple.MEAN_REVERSION
        frame = candles(random_walk(500, seed=9))
        params = StrategyFactory.validate_parameters(principle, STRATEGY_CASES[principle])
        result, _, _ = run_strategy(principle, params, frame)
        finals = [
            EventDrivenBacktester(principle, CostModel(0.001, bps / 10_000))
            .run(result).equity_curve[-1]["equity"]
            for bps in (0, 10, 50)
        ]
        self.assertGreaterEqual(finals[0], finals[1])
        self.assertGreaterEqual(finals[1], finals[2])

    def test_break_even_interpolation(self):
        rows = [
            {"slippage_bps": 0, "total_return_percentage": 4.0},
            {"slippage_bps": 10, "total_return_percentage": 2.0},
            {"slippage_bps": 20, "total_return_percentage": -2.0},
        ]
        self.assertAlmostEqual(BacktestService._break_even_bps(rows), 15.0)


class BacktestMatchesPaperTradingTests(unittest.TestCase):
    # Replays live paper trading candle by candle - strategy recomputed on
    # the data known at each close, order at the next open through the
    # Portfolio - and compares it with the event-driven backtest.

    def test_same_fills_as_candle_by_candle_paper_trading(self):
        principle = StrategyPrinciple.MEAN_REVERSION
        params = StrategyFactory.validate_parameters(principle, STRATEGY_CASES[principle])
        frame = candles(random_walk(320, seed=11))
        start = frame["timestamp"][150]
        costs = CostModel(0.001, 0.0005)

        full, _, _ = run_strategy(principle, params, frame)
        backtest = EventDrivenBacktester(principle, costs).run(full, start=start)

        paper = Portfolio(10_000)
        paper_fills = []
        for t in range(150, len(frame) - 1):
            known = frame.iloc[: t + 1].reset_index(drop=True)
            result, _, _ = run_strategy(principle, params, known)
            states, sources = target_states(result, principle, start)
            fills, _ = paper.rebalance(
                instrument_id=1,
                target=int(states[-1]),
                reference_price=float(frame["open"][t + 1]),
                timestamp=frame["timestamp"][t + 1],
                signal=sources[-1] or "exit_sync",
                costs=costs,
                allocation_fraction=1.0,
            )
            paper_fills += fills

        live_part = [f for f in backtest.fills if f.signal != "force_close"]
        self.assertGreater(len(paper_fills), 0)
        self.assertEqual(len(live_part), len(paper_fills))
        for a, b in zip(live_part, paper_fills):
            self.assertEqual(a.timestamp, b.timestamp)
            self.assertEqual(a.side, b.side)
            self.assertAlmostEqual(a.price, b.price, places=9)


class FakePaperRepository:
    def __init__(self):
        self.session = {
            "id": 1, "status": "running", "principle": "trend_following",
            "initial_capital": 1000, "cash": 1000, "equity": 1000, "realized_pnl": 0,
            "settings": {"takerFee": 0.1, "slippage": 0.0, "positionAllocation": 1.0},
        }
        self.positions = {}
        self.orders = []

    def transaction(self):
        from contextlib import nullcontext
        return nullcontext("tx")

    def get_session(self, session_id, user_id=None, conn=None, for_update=False):
        return dict(self.session)

    def get_positions(self, session_id, conn=None):
        return list(self.positions.values())

    def create_order(self, **order):
        self.orders.append(order)

    def create_trade(self, **trade):
        pass

    def upsert_position(self, **position):
        self.positions[position["instrument_id"]] = position

    def update_session_portfolio(self, session_id, **values):
        self.session.update(values)


class PaperExecutionTests(unittest.TestCase):
    def test_paper_buy_fills_at_the_ask_and_stores_the_quote(self):
        from modules.paper_trading.services.paper_execution_service import PaperExecutionService

        repo = FakePaperRepository()
        PaperExecutionService(repo).execute_signal(
            repo.session, instrument_id=1, signal="long", reference_price=100.0,
            candle_timestamp=T0, quote=Quote(bid=99.5, ask=100.5),
        )
        order = repo.orders[0]
        self.assertEqual(order["price_source"], "ask")
        self.assertAlmostEqual(order["fill_price"], 100.5)
        self.assertEqual((order["bid"], order["ask"]), (99.5, 100.5))
        self.assertAlmostEqual(repo.session["cash"], 1000 - order["fee"])


class TickerTests(unittest.TestCase):
    def test_ticker_message_becomes_a_quote(self):
        import asyncio
        from modules.market_data.services.market_data_service import MarketDataService

        service = MarketDataService()
        service._instrument_ids["BTC/USD"] = 7
        asyncio.run(service.handle_kraken_message({
            "channel": "ticker",
            "type": "update",
            "data": [{"symbol": "BTC/USD", "bid": 100.0, "bid_qty": 1.2,
                      "ask": 100.5, "ask_qty": 0.8, "last": 100.2}],
        }))
        quote = Quote.from_mapping(service.get_quote(7))
        self.assertEqual((quote.bid, quote.ask), (100.0, 100.5))
        self.assertIn(7, service._dirty_quotes)


class SharpeTests(unittest.TestCase):
    def test_periods_per_year_follow_timeframe(self):
        from modules.execution.metrics import periods_per_year
        self.assertEqual(periods_per_year("1d"), 365)
        self.assertEqual(periods_per_year("1h"), 365 * 24)
        self.assertEqual(periods_per_year("1m"), 365 * 24 * 60)
        hourly = pd.date_range(T0, periods=50, freq="h")
        self.assertAlmostEqual(periods_per_year(None, hourly), 365 * 24)

    def test_annualisation_uses_square_root_of_periods(self):
        from modules.execution.metrics import annualized_sharpe
        returns = [0.01, -0.005, 0.002, 0.004, -0.001]
        self.assertAlmostEqual(
            annualized_sharpe(returns, 8760) / annualized_sharpe(returns, 365),
            (8760 / 365) ** 0.5,
        )

    def test_backtest_and_paper_use_same_sharpe(self):
        from modules.paper_trading.services.paper_trading_analytics import PaperTradingAnalytics
        equity = [10_000, 10_050, 10_020, 10_100, 10_080]
        curve = [
            {"timestamp": (T0 + timedelta(hours=i)).isoformat(), "equity": e, "drawdown_percentage": 0}
            for i, e in enumerate(equity)
        ]
        backtest = BacktestService.__new__(BacktestService)._calculate_equity_metrics(
            curve, [], initial_capital=10_000, timeframe="1h"
        )
        paper = PaperTradingAnalytics.calculate_metrics(
            {"initial_capital": 10_000, "timeframe": "1h"}, curve, [], []
        )
        self.assertAlmostEqual(backtest["sharpe_ratio"], paper["sharpe_ratio"])
        self.assertEqual(backtest["sharpe_periods_per_year"], 8760)


class SpreadTests(unittest.TestCase):
    def test_candle_fill_pays_half_spread(self):
        costs = CostModel(spread_rate=0.002)  # 20 bps
        buy = make_fill(instrument_id=1, side="buy", quantity=2, reference_price=100,
                        quote=None, costs=costs, timestamp=T0, signal="long")
        sell = make_fill(instrument_id=1, side="sell", quantity=2, reference_price=100,
                         quote=None, costs=costs, timestamp=T0, signal="exit")
        self.assertAlmostEqual(buy.price, 100.1)
        self.assertAlmostEqual(sell.price, 99.9)
        self.assertEqual(buy.price_source, "candle_spread")
        self.assertAlmostEqual(buy.spread_cost, 0.2)

    def test_live_quote_overrides_estimate(self):
        costs = CostModel(spread_rate=0.01)
        fill = make_fill(instrument_id=1, side="buy", quantity=1, reference_price=100,
                         quote=Quote(bid=99.98, ask=100.02), costs=costs, timestamp=T0, signal="long")
        self.assertEqual((fill.price, fill.price_source), (100.02, "ask"))

    def test_per_instrument_spreads(self):
        costs = CostModel(spread_rate=0.001).with_spreads({2: 0.004})
        self.assertEqual(costs.spread_for(1), 0.001)
        self.assertEqual(costs.spread_for(2), 0.004)
        self.assertEqual(costs.with_slippage_bps(10).spread_for(2), 0.004)

    def test_backtest_return_drops_with_spread(self):
        signals = ["hold", "long", "hold", "exit_target", "hold", "short", "hold", "exit_target", "hold"]
        frame = candles(np.linspace(100, 104, len(signals)))
        frame["signal"] = signals
        plain = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel()).run(frame)
        spread = EventDrivenBacktester(
            StrategyPrinciple.TREND_FOLLOWING, CostModel(spread_rate=0.001)
        ).run(frame)
        self.assertLess(spread.equity_curve[-1]["equity"], plain.equity_curve[-1]["equity"])
        self.assertGreater(spread.total_spread_cost, 0)

    def test_resolve_observed_with_fallback(self):
        from modules.execution import spread as spread_module
        spread_module._cache.clear()
        estimates = {7: {"spread_bps": 1.5, "minutes": 500}, 8: {"spread_bps": 9.0, "minutes": 3}}
        rates, info = spread_module.resolve_spreads(
            {"spread_mode": "observed", "spread": 0.05}, [7, 8], estimates.get
        )
        self.assertAlmostEqual(rates[7], 1.5 / 10_000)
        self.assertAlmostEqual(rates[8], 5 / 10_000)  # too few minutes -> fixed 0.05%
        self.assertEqual([d["source"] for d in info["spreads"]], ["observed", "settings"])

        rates, _ = spread_module.resolve_spreads({"spreadMode": "fixed", "spread": 0.02}, [7], estimates.get)
        self.assertAlmostEqual(rates[7], 2 / 10_000)

    def test_worker_records_minute_spread(self):
        from modules.market_data.services.market_data_service import MarketDataService
        service = MarketDataService()
        for bid, ask, second in [(100.0, 100.02, 1), (100.0, 100.04, 30)]:
            service._record_spread(7, {"bid": bid, "ask": ask, "timestamp": T0.replace(second=second)})
        (row,) = service._dirty_spreads.values()
        self.assertEqual(row["samples"], 2)
        self.assertEqual(row["bucket_start"], T0)
        self.assertAlmostEqual(row["avg_spread_bps"], (0.02 / 100.01 + 0.04 / 100.02) / 2 * 10_000, places=6)


class RollingCointegrationTests(unittest.TestCase):
    def test_matches_statsmodels_engle_granger(self):
        from statsmodels.tsa.stattools import coint
        from indicators.indicator_service import IndicatorService

        rng = np.random.default_rng(7)
        n, window = 1200, 150
        log_b = np.cumsum(rng.normal(0, 0.01, n)) + 10
        log_a = np.cumsum(rng.normal(0, 0.01, n)) + 9
        log_a[600:] = 0.9 * log_b[600:] + rng.normal(0, 0.01, 600) + 1
        frame = pd.DataFrame({"close_a": np.exp(log_a), "close_b": np.exp(log_b)})

        pvalues = IndicatorService.calculate_rolling_cointegration_pvalues(frame, window)
        for t in range(window, n, 53):
            expected = coint(log_a[t - window:t], log_b[t - window:t], maxlag=0, autolag=None)[1]
            self.assertAlmostEqual(pvalues[t], expected, places=8)
        self.assertTrue(np.isnan(pvalues[:window]).all())

    def test_value_updates_every_candle_from_past_only(self):
        from indicators.indicator_service import IndicatorService
        rng = np.random.default_rng(3)
        frame = pd.DataFrame({
            "close_a": np.exp(np.cumsum(rng.normal(0, 0.01, 400)) + 5),
            "close_b": np.exp(np.cumsum(rng.normal(0, 0.01, 400)) + 5),
        })
        base = IndicatorService.calculate_rolling_cointegration_pvalues(frame, 100)
        changed = frame.copy()
        changed.loc[300:, "close_a"] *= 1.5
        other = IndicatorService.calculate_rolling_cointegration_pvalues(changed, 100)
        np.testing.assert_allclose(base[:301], other[:301])
        self.assertGreater(len(np.unique(np.round(base[100:200], 10))), 90)


class CointegrationFilterTests(unittest.TestCase):
    # The rolling cointegration gate must allow a cointegrated pair and block
    # entries for two independent random walks.

    def _run(self, log_a, log_b):
        from types import SimpleNamespace
        from strategies.pairs_trading import PairsTradingStrategy

        frame = pd.DataFrame({
            "timestamp": pd.date_range("2026-01-01", periods=len(log_a), freq="h", tz="UTC"),
            "close_a": np.exp(log_a),
            "close_b": np.exp(log_b),
        })
        params = SimpleNamespace(
            zscore_period=30, use_zscore=True, zscore_long_entry=-2, zscore_short_entry=2,
            zscore_exit=0, use_cointegration=True, cointegration_pvalue_threshold=0.05,
        )
        result, _, _ = PairsTradingStrategy().run(frame, params)
        return result

    def test_filter_distinguishes_pairs(self):
        rng = np.random.default_rng(0)
        base = np.cumsum(rng.normal(0, 0.01, 1500)) + 5
        paired = 1.2 * base + rng.normal(0, 0.02, 1500) + 0.5
        independent = np.cumsum(rng.normal(0, 0.01, 1500)) + 5

        good = self._run(paired, base)
        bad = self._run(independent, base)

        self.assertLess(good["cointegration_pvalue"].dropna().median(), 0.05)
        self.assertGreater(bad["cointegration_pvalue"].dropna().median(), 0.05)
        self.assertGreater(
            good["signal"].isin(["long", "short"]).sum(),
            bad["signal"].isin(["long", "short"]).sum(),
        )


if __name__ == "__main__":
    unittest.main()
