# Tests for the shared execution core (backtest + paper and live trading sessions).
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
from modules.execution.metrics import count_exit_reasons  # noqa: E402
from modules.execution.models import CostModel, Fill, Quote  # noqa: E402
from modules.execution.portfolio import Portfolio  # noqa: E402
from modules.execution.signals import pair_frame, run_strategy, target_states  # noqa: E402
from modules.execution.venue import OrderRequest, SimulatedVenue  # noqa: E402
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
        # Session analytics replays stored fills with apply_fill; it must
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


class PendingVenue:
    # Accepts every order but never fills it, like a live order whose
    # outcome is not known yet.
    def __init__(self):
        self.orders = []

    def submit(self, order):
        self.orders.append(order)
        return None


class ExecutionVenueTests(unittest.TestCase):
    def test_simulated_venue_matches_fill_model(self):
        costs = CostModel(0.001, 0.0005)
        quote = Quote(bid=99.0, ask=101.0)
        order = OrderRequest(instrument_id=1, side="buy", quantity=2.0, reference_price=100.0,
                             quote=quote, costs=costs, timestamp=T0, signal="long")
        expected = make_fill(instrument_id=1, side="buy", quantity=2.0, reference_price=100.0,
                             quote=quote, costs=costs, timestamp=T0, signal="long")
        self.assertEqual(SimulatedVenue().submit(order), expected)

    def test_pending_order_does_not_change_the_portfolio(self):
        portfolio = Portfolio(1000, is_spot=True)
        venue = PendingVenue()
        fills, trades = portfolio.rebalance(instrument_id=1, target=1, reference_price=100, timestamp=T0,
                                            signal="buy", costs=CostModel(), allocation_fraction=1.0,
                                            venue=venue)
        self.assertEqual((fills, trades), ([], []))
        self.assertEqual(len(venue.orders), 1)
        self.assertEqual(venue.orders[0].side, "buy")
        self.assertEqual(portfolio.cash, 1000)
        self.assertEqual(portfolio.position(1).direction, 0)

    def test_pending_close_does_not_open_the_reversal(self):
        portfolio = Portfolio(1000)
        portfolio.rebalance(instrument_id=1, target=1, reference_price=100, timestamp=T0,
                            signal="long", costs=CostModel(), allocation_fraction=1.0)
        venue = PendingVenue()
        fills, _ = portfolio.rebalance(instrument_id=1, target=-1, reference_price=90, timestamp=T0,
                                       signal="short", costs=CostModel(), allocation_fraction=1.0,
                                       venue=venue)
        self.assertEqual(fills, [])
        self.assertEqual([o.side for o in venue.orders], ["sell"])
        self.assertEqual(portfolio.position(1).direction, 1)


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

    def test_no_break_even_when_losing_without_slippage(self):
        rows = [
            {"slippage_bps": 0, "total_return_percentage": -99.98},
            {"slippage_bps": 10, "total_return_percentage": -99.98},
        ]
        self.assertIsNone(BacktestService._break_even_bps(rows))


class BacktestMatchesTradingSessionTests(unittest.TestCase):
    # Replays a trading session candle by candle - strategy recomputed on
    # the data known at each close, order at the next open through the
    # Portfolio - and compares it with the event-driven backtest.

    def test_same_fills_as_candle_by_candle_trading_session(self):
        principle = StrategyPrinciple.MEAN_REVERSION
        params = StrategyFactory.validate_parameters(principle, STRATEGY_CASES[principle])
        frame = candles(random_walk(320, seed=11))
        start = frame["timestamp"][150]
        costs = CostModel(0.001, 0.0005)

        full, _, _ = run_strategy(principle, params, frame)
        backtest = EventDrivenBacktester(principle, costs).run(full, start=start)

        session = Portfolio(10_000)
        session_fills = []
        for t in range(150, len(frame) - 1):
            known = frame.iloc[: t + 1].reset_index(drop=True)
            result, _, _ = run_strategy(principle, params, known)
            states, sources = target_states(result, principle, start)
            fills, _ = session.rebalance(
                instrument_id=1,
                target=int(states[-1]),
                reference_price=float(frame["open"][t + 1]),
                timestamp=frame["timestamp"][t + 1],
                signal=sources[-1] or "exit_sync",
                costs=costs,
                allocation_fraction=1.0,
            )
            session_fills += fills

        live_part = [f for f in backtest.fills if f.signal != "force_close"]
        self.assertGreater(len(session_fills), 0)
        self.assertEqual(len(live_part), len(session_fills))
        for a, b in zip(live_part, session_fills):
            self.assertEqual(a.timestamp, b.timestamp)
            self.assertEqual(a.side, b.side)
            self.assertAlmostEqual(a.price, b.price, places=9)


class FakeSessionRepository:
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


class SessionExecutionTests(unittest.TestCase):
    def test_paper_buy_fills_at_the_ask_and_stores_the_quote(self):
        from modules.trading.services.execution_service import SessionExecutionService

        repo = FakeSessionRepository()
        SessionExecutionService(repo).execute_signal(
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

    def test_backtest_and_sessions_use_same_sharpe(self):
        from modules.trading.services.analytics import SessionAnalytics
        equity = [10_000, 10_050, 10_020, 10_100, 10_080]
        curve = [
            {"timestamp": (T0 + timedelta(hours=i)).isoformat(), "equity": e, "drawdown_percentage": 0}
            for i, e in enumerate(equity)
        ]
        backtest = BacktestService.__new__(BacktestService)._calculate_equity_metrics(
            curve, [], initial_capital=10_000, timeframe="1h"
        )
        session = SessionAnalytics.calculate_metrics(
            {"initial_capital": 10_000, "timeframe": "1h"}, curve, [], []
        )
        self.assertAlmostEqual(backtest["sharpe_ratio"], session["sharpe_ratio"])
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


class MackinnonVectorisedTests(unittest.TestCase):
    def test_equals_statsmodels_for_every_branch(self):
        from statsmodels.tsa.adfvalues import mackinnonp
        from indicators.indicator_service import IndicatorService

        # Covers below min, the small-p and large-p polynomials and above max.
        tstats = np.concatenate([np.linspace(-25, 5, 601), [-np.inf, np.nan]])
        result = IndicatorService.mackinnon_pvalues(tstats)

        for value, pvalue in zip(tstats, result):
            if np.isnan(value):
                self.assertTrue(np.isnan(pvalue))
            else:
                self.assertAlmostEqual(pvalue, mackinnonp(value, regression="c", N=2), places=12)


class BacktesterEquityCurveTests(unittest.TestCase):
    def test_points_use_candle_timestamps_and_prices(self):
        principle = StrategyPrinciple.TREND_FOLLOWING
        params = StrategyFactory.validate_parameters(principle, STRATEGY_CASES[principle])
        frame = candles(random_walk(300, seed=4), step=timedelta(minutes=1))
        result, _, _ = run_strategy(principle, params, frame)
        run = EventDrivenBacktester(principle, CostModel(0.001, 0.0005)).run(result)

        self.assertEqual(len(run.equity_curve), len(frame))
        for point, (_, row) in zip(run.equity_curve, frame.iterrows()):
            self.assertEqual(point["timestamp"], pd.Timestamp(row["timestamp"]).isoformat())
            self.assertEqual(point["price"], float(row["close"]))
            if not point["position_active"]:
                self.assertEqual(point["position_percentage"], 0.0)
        self.assertTrue(any(p["position_active"] for p in run.equity_curve))


class AccountDepletionTests(unittest.TestCase):
    # High costs on many 1m trades used to push the equity far below zero,
    # which flipped the sign of the returns (positive Sharpe on a big loss).

    def _run(self):
        # Short at 100, then the price jumps to 250: the loss is larger than
        # the equity. The later "long" signal must not be traded any more.
        closes = [100, 100, 100, 101, 250, 240, 230, 220, 210, 200]
        signals = ["short", "hold", "hold", "hold", "hold", "hold", "long", "hold", "hold", "hold"]
        frame = candles(closes, step=timedelta(minutes=1))
        frame["open"] = frame["close"]
        frame["signal"] = signals
        run = EventDrivenBacktester(StrategyPrinciple.TREND_FOLLOWING, CostModel(0.001, 0.0005)).run(frame)
        metrics = BacktestService.__new__(BacktestService)._calculate_equity_metrics(
            run.equity_curve, run.trades, initial_capital=10_000, timeframe="1m"
        )
        return run, metrics

    def test_costs_alone_do_not_push_equity_below_zero(self):
        principle = StrategyPrinciple.TREND_FOLLOWING
        params = StrategyFactory.validate_parameters(
            principle, {"use_moving_averages": True, "short_ma_period": 3, "long_ma_period": 8}
        )
        frame = candles(random_walk(6000, seed=31), step=timedelta(minutes=1))
        result, _, _ = run_strategy(principle, params, frame)
        run = EventDrivenBacktester(principle, CostModel(0.01, 0.005)).run(result)
        self.assertTrue(all(p["equity"] > 0 for p in run.equity_curve))

    def test_trading_stops_when_equity_is_used_up(self):
        run, _ = self._run()
        self.assertIsNotNone(run.ruined_at)
        equity = [p["equity"] for p in run.equity_curve]
        ruin = next(i for i, p in enumerate(run.equity_curve) if p["timestamp"] == run.ruined_at)
        self.assertTrue(all(e > 0 for e in equity[:ruin]))
        self.assertEqual(len(set(equity[ruin:])), 1)
        self.assertTrue(all(not p["position_active"] for p in run.equity_curve[ruin:]))
        self.assertEqual(run.trades[-1]["exit_reason"], "ruin")
        self.assertLessEqual(run.fills[-1].timestamp.isoformat(), run.ruined_at)

    def test_metrics_stay_meaningful(self):
        _, metrics = self._run()
        self.assertLess(metrics["total_return"], -9_000)
        self.assertLess(metrics["sharpe_ratio"], 0)
        self.assertLessEqual(metrics["max_drawdown_percentage"], 100.0)

    def test_negative_equity_returns_are_ignored_for_sharpe(self):
        curve = [
            {"timestamp": (T0 + timedelta(minutes=i)).isoformat(), "equity": e}
            for i, e in enumerate([10_000, 5_000, -1_000, -2_000, -1_500])
        ]
        metrics = BacktestService.__new__(BacktestService)._calculate_equity_metrics(
            curve, [], initial_capital=10_000, timeframe="1m"
        )
        self.assertLess(metrics["sharpe_ratio"], 0)
        self.assertEqual(metrics["max_drawdown_percentage"], 100.0)


class FixedSizingCapTests(unittest.TestCase):
    def test_position_is_not_larger_than_equity(self):
        portfolio = Portfolio(10_000)
        portfolio.cash = 2_000  # after losses
        fills, _ = portfolio.rebalance(
            instrument_id=1, target=1, reference_price=100.0, timestamp=T0,
            signal="long", costs=CostModel(), allocation_fraction=1.0, sizing="fixed",
        )
        self.assertAlmostEqual(fills[0].quantity * fills[0].price, 2_000)

    def test_no_new_position_without_equity(self):
        portfolio = Portfolio(10_000)
        portfolio.cash = -50
        fills, _ = portfolio.rebalance(
            instrument_id=1, target=-1, reference_price=100.0, timestamp=T0,
            signal="short", costs=CostModel(), allocation_fraction=1.0, sizing="fixed",
        )
        self.assertEqual(fills, [])


class TradeDurationTests(unittest.TestCase):
    def test_long_and_short_trades_have_a_duration(self):
        trades = [
            {"timestamp": T0.isoformat(), "action": "long", "pnl": 0.0},
            {"timestamp": (T0 + timedelta(hours=2)).isoformat(), "action": "exit", "pnl": 10.0},
            {"timestamp": (T0 + timedelta(hours=2)).isoformat(), "action": "short", "pnl": 0.0},
            {"timestamp": (T0 + timedelta(hours=6)).isoformat(), "action": "exit", "pnl": -5.0},
        ]
        curve = [{"timestamp": T0.isoformat(), "equity": 10_000}, {"timestamp": T0.isoformat(), "equity": 10_005}]
        metrics = BacktestService.__new__(BacktestService)._calculate_equity_metrics(
            curve, trades, initial_capital=10_000, timeframe="1h"
        )
        self.assertAlmostEqual(metrics["avg_trade_duration"], 3.0)
        self.assertEqual(metrics["number_of_trades"], 2)
        self.assertAlmostEqual(metrics["win_rate"], 50.0)


class BacktestDataEndTests(unittest.TestCase):
    def test_end_date_is_capped(self):
        from datetime import date
        limit = BacktestService.BACKTEST_DATA_END
        self.assertEqual(BacktestService._cap_end_date(date(2030, 1, 1), date(2026, 1, 1)), limit)
        self.assertEqual(BacktestService._cap_end_date(date(2026, 5, 1), date(2026, 1, 1)), date(2026, 5, 1))

    def test_period_after_the_limit_is_refused(self):
        from datetime import date, timedelta as days
        start = BacktestService.BACKTEST_DATA_END + days(days=1)
        with self.assertRaises(ValueError):
            BacktestService._cap_end_date(start + days(days=10), start)


class BacktestExecutionDatesTests(unittest.TestCase):
    def test_split_dates_come_from_the_history_row_or_snapshot(self):
        from datetime import date
        from domain_models.backtest_execution import BacktestExecution

        row = {
            "id": 1, "strategy_id": 2, "created_at": "2026-12-08T10:00:00+00:00",
            "start_time": "2026-01-01", "end_time": "2026-09-30", "initial_capital": 10_000,
            "train_end_date": "2026-06-30", "test_start_date": "2026-06-30", "timeframe": "1m",
        }
        result = BacktestExecution.from_dict(row).to_dict()
        self.assertEqual(result["train_start_date"], date(2026, 1, 1))
        self.assertEqual(result["train_end_date"], date(2026, 6, 30))
        self.assertEqual(result["test_start_date"], date(2026, 6, 30))
        self.assertEqual(result["test_end_date"], date(2026, 9, 30))
        self.assertEqual(result["timeframe"], "1m")

        snapshot_row = {k: v for k, v in row.items() if k not in {"train_end_date", "test_start_date"}}
        snapshot_row["result_snapshot"] = {
            "training": {"start_date": "2026-01-01", "end_date": "2026-05-15"},
            "testing": {"start_date": "2026-05-15", "end_date": "2026-09-30"},
        }
        result = BacktestExecution.from_dict(snapshot_row).to_dict()
        self.assertEqual(result["train_end_date"], date(2026, 5, 15))
        self.assertEqual(result["test_start_date"], date(2026, 5, 15))


class SkippedOrderCountTests(unittest.TestCase):
    # A signal whose order is too small is retried every candle while the
    # strategy keeps that target; it must count as one skipped signal.

    def _run(self, signals, capital):
        from modules.execution.order_limits import OrderLimits
        frame = candles([100.0] * len(signals), step=timedelta(minutes=1))
        frame["open"] = frame["close"]
        frame["signal"] = signals
        costs = CostModel().with_order_limits({1: OrderLimits(min_cost=50.0)})
        return EventDrivenBacktester(
            StrategyPrinciple.TREND_FOLLOWING, costs, initial_capital=capital
        ).run(frame)

    def test_retries_of_one_signal_count_once(self):
        run = self._run(["long"] + ["hold"] * 9, capital=20.0)
        self.assertEqual(run.skipped_orders, 1)
        self.assertEqual(run.skipped_order_attempts, 9)
        self.assertEqual(run.fills, [])
        first = run.first_skipped_order
        self.assertAlmostEqual(first["equity"], 20.0)
        self.assertAlmostEqual(first["minimum_value"], 50.0)
        self.assertLess(first["order_value"], 50.0)

    def test_a_new_signal_counts_again(self):
        run = self._run(["long", "hold", "exit_target", "hold", "short", "hold", "hold"], capital=20.0)
        self.assertEqual(run.skipped_orders, 2)

    def test_no_skips_with_enough_capital(self):
        run = self._run(["long"] + ["hold"] * 4, capital=10_000.0)
        self.assertEqual(run.skipped_orders, 0)
        self.assertIsNone(run.first_skipped_order)


class FakeStrategyRepository:
    def __init__(self, strategy):
        self.strategy = strategy
        self.position_settings = None

    def get_strategy_by_id(self, strategy_id):
        return self.strategy

    def get_settings(self, user_id):
        return {"taker_fee": 0.1, "slippage": 0.05}

    def set_position_settings(self, strategy_id, position_sizing, position_allocation):
        self.position_settings = (strategy_id, position_sizing, position_allocation)


class FakeMarketData:
    # Serves candles like the database query (start inclusive, end exclusive)
    # and counts how often candles are loaded.
    def __init__(self, frames):
        self.frames = frames
        self.calls = 0

    def get_market_data_one_currency(self, crypto, timeframe, start_date=None, end_date=None):
        self.calls += 1
        frame = self.frames[crypto]
        mask = np.ones(len(frame), dtype=bool)
        if start_date is not None:
            mask &= (frame["timestamp"] >= BacktestService._range_start(start_date)).to_numpy()
        if end_date is not None:
            mask &= (frame["timestamp"] < BacktestService._end_exclusive(end_date)).to_numpy()
        return frame[mask].to_dict(orient="records")


class FakeBacktestRepository:
    def save_backtest_execution(self, **kwargs):
        return 1


class RunBacktestLoadsOnceTests(unittest.TestCase):
    def _service(self, principle, raw_parameters, frames, crypto2=None):
        from types import SimpleNamespace
        strategy = SimpleNamespace(
            id=1, user_id=1, title="t", principle=principle, parameters=raw_parameters,
            crypto1=1, crypto2=crypto2, timeframe="1m",
        )
        market_data = FakeMarketData(frames)
        service = BacktestService(
            strategy_repository=FakeStrategyRepository(strategy),
            market_data_repository=market_data,
            backtest_repository=FakeBacktestRepository(),
        )
        return service, market_data, strategy

    def _check(self, principle, raw_parameters, frames, crypto2=None):
        from datetime import date
        from types import SimpleNamespace
        service, market_data, strategy = self._service(principle, raw_parameters, frames, crypto2)
        request = SimpleNamespace(
            strategy_id=1,
            train_start_date=date(2026, 1, 2), train_end_date=date(2026, 1, 3),
            test_start_date=date(2026, 1, 4), test_end_date=date(2026, 1, 5),
            position_sizing="fixed", position_allocation=1.0, initial_capital=10_000.0,
        )
        result = service.run_backtest(request, user_id=1)
        legs = 2 if crypto2 is not None else 1
        self.assertEqual(market_data.calls, legs)
        # The sizing of the backtest is saved on the strategy for paper and live trading.
        self.assertEqual(service.repository.position_settings, (1, "fixed", 1.0))

        # Reference: each period loaded and run on its own, as before.
        parameters = StrategyFactory.validate_parameters(principle, raw_parameters)
        periods = {
            "training": (request.train_start_date, request.train_end_date),
            "testing": (request.test_start_date, request.test_end_date),
            "combined": (request.train_start_date, request.test_end_date),
        }
        for name, (start, end) in periods.items():
            expected = service._run_backtest_period(
                principle=principle, parameters=parameters, crypto1=1, crypto2=crypto2,
                timeframe="1m", start_date=start, end_date=end, taker_fee=0.001,
                slippage_rate=0.0005, user_settings={"taker_fee": 0.1, "slippage": 0.05},
            )
            self.assertEqual(result[name]["metrics"], expected["metrics"], name)
            self.assertEqual(result[name]["trades"], expected["trades"], name)
            self.assertEqual(result[name]["equity_curve"], expected["equity_curve"], name)
            self.assertTrue(result[name]["trades"], name)

    def test_single_asset(self):
        principle = StrategyPrinciple.MEAN_REVERSION
        frame = candles(random_walk(5 * 1440, seed=21, start=100.0), step=timedelta(minutes=1))
        self._check(principle, STRATEGY_CASES[principle], {1: frame})

    def test_pairs(self):
        rng = np.random.default_rng(8)
        a = candles(random_walk(5 * 1440, seed=22), step=timedelta(minutes=1))
        b = a.copy()
        b["close"] = a["close"] * np.exp(rng.normal(0, 0.003, len(a)))
        b["open"] = a["open"] * np.exp(rng.normal(0, 0.003, len(a)))
        self._check(
            StrategyPrinciple.PAIRS_TRADING,
            {"use_zscore": True, "zscore_period": 60, "use_cointegration": True},
            {1: a, 2: b},
            crypto2=2,
        )


class ExitReasonTests(unittest.TestCase):
    def test_raw_reasons_are_grouped(self):
        counts = count_exit_reasons(
            ["rule", "rule", "partial_sell", "stop_loss", "target", "mean", "time", "force_close", "ruin", "exit_manual"]
        )
        self.assertEqual(counts, {"rule_sell": 3, "target": 2, "stop": 1, "time": 1, "force_close": 3})

    def test_spot_rule_exits_are_counted(self):
        service = BacktestService.__new__(BacktestService)
        curve = [{"timestamp": "2026-01-01T00:00:00Z", "equity": 1000.0},
                 {"timestamp": "2026-01-01T01:00:00Z", "equity": 1010.0}]
        trades = [
            {"action": "buy", "timestamp": "2026-01-01T00:00:00Z"},
            {"action": "sell", "pnl": 10.0, "exit_reason": "rule", "timestamp": "2026-01-01T01:00:00Z"},
            {"action": "buy", "timestamp": "2026-01-01T01:00:00Z"},
            {"action": "sell", "pnl": -5.0, "exit_reason": "force_close", "timestamp": "2026-01-01T01:00:00Z"},
        ]
        metrics = service._calculate_equity_metrics(curve, trades, 1000.0, timeframe="1h")
        self.assertEqual(metrics["exit_reasons"], {"rule_sell": 1, "target": 0, "stop": 0, "time": 0, "force_close": 1})


if __name__ == "__main__":
    unittest.main()
