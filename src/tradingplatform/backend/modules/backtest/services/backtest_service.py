from datetime import date, datetime, timedelta
import pandas as pd
import numpy as np

from modules.strategy.repositories.strategy_repo import StrategyRepository
from modules.market_data.repositories.market_data_repo import MarketDataRepository
from modules.backtest.repositories.backtest_repo import BacktestRepository

from modules.strategy.schemas.strategy import StrategyPrinciple

from strategies.strategy_factory import StrategyFactory
from indicators.indicator_service import IndicatorService

from modules.execution.backtester import EventDrivenBacktester
from modules.execution.metrics import annualized_sharpe, periods_per_year
from modules.execution.backtester import INSTRUMENT_A, INSTRUMENT_B
from modules.execution.costs import cost_summary, maker_fee_percent, taker_fee_percent
from modules.execution.models import CostModel
from modules.execution.spread import resolve_spreads
from modules.execution.order_limits import check_same_quote, quote_asset_for, resolve_order_limits
from modules.execution.signals import TIMEFRAME_DELTAS, candles_to_frame, pair_frame, run_strategy, warmup_candles_for_lookback


class BacktestService:
    STARTING_CAPITAL = 10_000.0
    # Backtests use market data up to and including this day. The candles
    # after it have a gap that still has to be repaired; move this date (or
    # set it to None) once the data is complete again.
    BACKTEST_DATA_END = date(2026, 9, 30)
    # A preview on a short timeframe shows at most this many candles (the
    # last ones of the requested period), so the chart stays fast: 7 days of
    # 1m, 35 days of 5m, 105 days of 15m.
    PREVIEW_MAX_CANDLES = 10_080
    PREVIEW_CAPPED_TIMEFRAMES = {"1m", "5m", "15m"}

    @classmethod
    def _cap_end_date(cls, end_date, start_date=None):
        # Clamp a requested end date to BACKTEST_DATA_END.
        if cls.BACKTEST_DATA_END is None or end_date is None:
            return end_date
        limit = cls.BACKTEST_DATA_END
        if start_date is not None and start_date > limit:
            raise ValueError(
                f"Backtests can only use market data up to {limit.isoformat()}; "
                "the period after that has a data gap."
            )
        return min(end_date, limit)

    def __init__(
        self,
        strategy_repository=None,
        market_data_repository=None,
        backtest_repository=None,
    ):
        self.repository = strategy_repository or StrategyRepository()
        self.market_data_repository = market_data_repository or MarketDataRepository()
        self.backtest_repository = backtest_repository or BacktestRepository()

    def _get_enabled_parameters(self, principle, parameters):
        return StrategyFactory.get_enabled_parameters(principle, parameters)

    def _get_max_lookback(self, parameters):
        return StrategyFactory.get_max_lookback(parameters)

    def _calculate_warmup_start(self, start_date, timeframe, lookback):
        if start_date is None:
            return None

        if isinstance(start_date, str):
            try:
                start_date = datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                start_date = pd.to_datetime(start_date).to_pydatetime()
        elif isinstance(start_date, date) and not isinstance(start_date, datetime):
            start_date = datetime.combine(start_date, datetime.min.time())

        # Same warmup rule as paper and live trading (modules.execution.signals.warmup_candles).
        candles = warmup_candles_for_lookback(lookback)

        delta = TIMEFRAME_DELTAS.get(timeframe)
        return start_date - delta * candles if delta else start_date

    @staticmethod
    def _end_exclusive(end_date):
        # A plain date (or "YYYY-MM-DD") includes that whole day.
        if end_date is None:
            return None
        if isinstance(end_date, str) and len(end_date) == 10:
            return pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
        if isinstance(end_date, date) and not isinstance(end_date, datetime):
            return pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
        return pd.Timestamp(end_date, tz="UTC")

    def _filter_requested_range(self, df, start_date, end_date):
        if df.empty:
            return df

        result = df.copy()
        result["timestamp"] = pd.to_datetime(result["timestamp"], utc=True)

        if start_date is not None:
            result = result[result["timestamp"] >= pd.Timestamp(start_date, tz="UTC")]

        if end_date is not None:
            result = result[result["timestamp"] < self._end_exclusive(end_date)]

        return result.reset_index(drop=True)

    def _filter_equity_curve(self, equity_curve, start_date, end_date):
        if not equity_curve:
            return []

        result = []
        start_timestamp = None
        end_timestamp = self._end_exclusive(end_date)

        if start_date is not None:
            start_timestamp = pd.Timestamp(start_date, tz="UTC")

        for item in equity_curve:
            timestamp = pd.Timestamp(item["timestamp"])
            if start_timestamp is not None and timestamp < start_timestamp:
                continue
            if end_timestamp is not None and timestamp >= end_timestamp:
                continue
            result.append(item)

        return result

    @staticmethod
    def _period_returns(equity_values):
        # Return per candle relative to the equity before it. Candles that
        # start from an equity <= 0 have no meaningful return (the sign
        # flips), so they are left out; the backtest stops at that point.
        previous = equity_values.shift(1)
        valid = previous > 0
        return ((equity_values[valid] - previous[valid]) / previous[valid]).tolist()

    def _calculate_equity_metrics(self, equity_curve, trades=None, initial_capital=10000.0, active_bars=0, timeframe=None):
        if trades is None:
            trades = []

        total_bars = max(len(equity_curve), 1)
        if equity_curve and any(
            "position_active" in point
            for point in equity_curve
        ):
            active_curve_bars = sum(
                1
                for point in equity_curve
                if point.get("position_active", False)
            )

            market_exposure_pct = (active_curve_bars/ total_bars) * 100.0
        else:
            market_exposure_pct = (active_bars/ total_bars) * 100.0

        market_exposure_pct = min(
            100.0,
            max(0.0, market_exposure_pct)
        )

        if not equity_curve:
            return {
                "starting_capital": float(initial_capital),
                "ending_capital": float(initial_capital),
                "total_return": 0.0,
                "total_return_percentage": 0.0,
                "max_drawdown_percentage": 0.0,
                "sharpe_ratio": 0.0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "number_of_trades": 0,
                "market_exposure_percentage": 0.0,
                "avg_trade_duration": 0.0,
                "total_fees": 0.0,
                "win_loss_ratio": 0.0,
                "exit_reasons": {}
            }

        equity_values = pd.Series([item["equity"] for item in equity_curve], dtype=float)

        # The first candle never has a fill (orders execute at the next open),
        # so its equity is the initial capital.
        starting_capital = float(initial_capital)
        ending_capital = float(equity_curve[-1]["equity"])
        total_return = ending_capital - starting_capital
        
        total_return_percentage = 0.0
        if starting_capital != 0:
            total_return_percentage = (total_return / starting_capital) * 100.0

        # Peak includes the starting capital; a loss of everything is 100 %.
        running_max = equity_values.cummax().clip(lower=starting_capital)
        drawdown = ((running_max - equity_values) / running_max).clip(lower=0.0, upper=1.0)
        max_drawdown_percentage = float(drawdown.max()) * 100.0

        sharpe = 0.0
        win_rate = 0.0
        profit_factor = 0.0
        avg_trade_duration = 0.0
        win_loss_ratio = 0.0

        rule_based_trades = [
            t
            for t in trades
            if t.get("action") in {"buy", "sell"}
        ]

        if rule_based_trades:
            closed_trades = [
                t
                for t in rule_based_trades
                if t.get("action") == "sell"
                and t.get("pnl") is not None
            ]
        else:
            closed_trades = [
                t
                for t in trades
                if t.get("action") == "exit"
            ]

        num_trades = len(closed_trades)

        total_fees = sum(t.get("fees", 0.0) for t in trades)

        exit_reasons = {}
        for t in closed_trades:
            reason = t.get("exit_reason", "target")
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1

        # Annualise per candle: sqrt(525600) for 1m, sqrt(8760) for 1h,
        # sqrt(365) for 1d (crypto trades 24/7).
        per_year = periods_per_year(timeframe, (point.get("timestamp") for point in equity_curve))
        if len(equity_values) > 1:
            sharpe = float(annualized_sharpe(self._period_returns(equity_values), per_year))

        if num_trades > 0:
            winning_trades = [t for t in closed_trades if t.get("pnl", 0) > 0]
            losing_trades = [t for t in closed_trades if t.get("pnl", 0) < 0]
            win_rate = (len(winning_trades) / num_trades) * 100.0
            
            gross_profit = sum(t.get("pnl", 0) for t in winning_trades)
            gross_loss = abs(sum(t.get("pnl", 0) for t in losing_trades))
            
            if gross_loss > 0:
                profit_factor = float(gross_profit / gross_loss)
            elif gross_profit > 0:
                profit_factor = None

            avg_win = gross_profit / len(winning_trades) if len(winning_trades) > 0 else 0.0
            avg_loss = gross_loss / len(losing_trades) if len(losing_trades) > 0 else 0.0
            if avg_loss > 0:
                win_loss_ratio = avg_win / avg_loss

            if num_trades > 0:
                durations = []

                entry_timestamp = None

                # Entries: buy (spot) or long/short; exits: sell or exit.
                # A reversal logs the exit before the new entry.
                for trade in trades:
                    action = trade.get("action")

                    if action in {"buy", "long", "short"}:
                        entry_timestamp = pd.Timestamp(
                            trade["timestamp"]
                        )

                    elif (
                        action in {"sell", "exit"}
                        and entry_timestamp is not None
                    ):
                        exit_timestamp = pd.Timestamp(
                            trade["timestamp"]
                        )

                        duration = (
                            exit_timestamp
                            - entry_timestamp
                        ).total_seconds()

                        if duration >= 0:
                            durations.append(
                                duration / 3600.0
                            )

                        # Only reset after a complete exit.
                        if trade.get("exit_reason") != "partial_sell":
                            entry_timestamp = None

                if durations:
                    avg_trade_duration = (
                        sum(durations) / len(durations)
                    )

        return {
            "starting_capital": starting_capital,
            "ending_capital": ending_capital,
            "total_return": float(total_return),
            "total_return_percentage": float(total_return_percentage),
            "max_drawdown_percentage": float(max_drawdown_percentage),
            "sharpe_ratio": sharpe,
            "sharpe_periods_per_year": float(per_year),
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "number_of_trades": num_trades,
            "market_exposure_percentage": float(market_exposure_pct),
            "avg_trade_duration": float(avg_trade_duration),
            "total_fees": float(total_fees),
            "win_loss_ratio": float(win_loss_ratio),
            "exit_reasons": exit_reasons
        }

    # ------------------------------------------------------------------
    # Simulation. Uses the shared strategy runner (modules.execution.signals)
    # and the event-driven engine (modules.execution.backtester), i.e. the
    # same signal interpretation, order sizing, fill model and portfolio
    # accounting as paper and live trading.
    # ------------------------------------------------------------------
    @staticmethod
    def _range_start(start_date):
        if start_date is None:
            return None
        timestamp = pd.Timestamp(start_date)
        return timestamp.tz_localize("UTC") if timestamp.tzinfo is None else timestamp.tz_convert("UTC")

    def _load_candles(self, crypto, timeframe, start_date, end_date):
        # The DataFrame variant skips building a dict per candle; repositories
        # without it (e.g. test doubles) fall back to the list of dicts.
        load_frame = getattr(self.market_data_repository, "get_market_data_frame", None)
        if load_frame is not None:
            return load_frame(crypto=crypto, timeframe=timeframe, start_date=start_date, end_date=end_date)
        return self.market_data_repository.get_market_data_one_currency(
            crypto=crypto, timeframe=timeframe, start_date=start_date, end_date=end_date,
        )

    def _currencies_fn(self):
        return getattr(self.market_data_repository, "get_currencies", None)

    def _quote_currency(self, crypto1) -> str:
        # Capital, prices and costs of a backtest are in the pair's quote currency.
        return quote_asset_for(crypto1, self._currencies_fn())

    def _load_strategy_frame(self, principle, crypto1, crypto2, timeframe, calculation_start_date, end_date):
        if principle == StrategyPrinciple.PAIRS_TRADING:
            if crypto1 == crypto2:
                raise ValueError("Pairs Trading requires two different cryptocurrencies.")
            check_same_quote([crypto1, crypto2], self._currencies_fn())

            data_a = self._load_candles(crypto1, timeframe, calculation_start_date, end_date)
            data_b = self._load_candles(crypto2, timeframe, calculation_start_date, end_date)

            if len(data_a) == 0 or len(data_b) == 0:
                missing = "first" if len(data_a) == 0 else "second"
                raise ValueError(
                    f"There is no {timeframe} market data for the {missing} asset in this period. "
                    "Choose a later dataset start date; both assets need data for the whole period."
                )

            frame = pair_frame(candles_to_frame(data_a), candles_to_frame(data_b))
            self._check_frame(principle, frame)
            return frame

        raw_data = self._load_candles(crypto1, timeframe, calculation_start_date, end_date)

        if len(raw_data) == 0:
            raise ValueError("No market data found.")

        frame = candles_to_frame(raw_data)
        self._check_frame(principle, frame)
        return frame

    @staticmethod
    def _check_frame(principle, frame):
        if principle == StrategyPrinciple.PAIRS_TRADING:
            if len(frame) < 20:
                raise ValueError("Not enough overlapping market data between the two pairs.")
        elif frame.empty:
            raise ValueError("No valid market data found.")

    def _slice_frame(self, principle, frame, calculation_start_date, end_date):
        # Cut one period (with its own warmup) out of a frame that was loaded
        # once for the whole backtest. Same bounds as the database query, so
        # the strategy sees exactly the candles it would have loaded itself.
        mask = np.ones(len(frame), dtype=bool)
        start = self._range_start(calculation_start_date)
        if start is not None:
            mask &= (frame["timestamp"] >= start).to_numpy()
        end = self._end_exclusive(end_date)
        if end is not None:
            mask &= (frame["timestamp"] < end).to_numpy()

        sliced = frame[mask].reset_index(drop=True)
        if principle != StrategyPrinciple.PAIRS_TRADING and sliced.empty:
            raise ValueError("No market data found.")
        self._check_frame(principle, sliced)
        return sliced

    def _simulate(self, principle, strategy_result, start_date, costs, initial_capital, position_sizing, position_allocation):
        backtester = EventDrivenBacktester(
            principle,
            costs,
            initial_capital=initial_capital,
            sizing=position_sizing,
            allocation=position_allocation,
        )
        return backtester.run(strategy_result, start=self._range_start(start_date))

    def _with_spread(self, costs, user_settings, crypto1, crypto2):
        # Historical candles have no bid/ask, so the backtest pays an
        # estimated half spread on every fill (see modules.execution.spread).
        # The backtester uses placeholder ids A/B for the instruments.
        rates, info = resolve_spreads(
            user_settings,
            [crypto1, crypto2],
            getattr(self.market_data_repository, "get_spread_estimate", None),
        )
        placeholder_rates = {INSTRUMENT_A: rates.get(int(crypto1), 0.0)}
        if crypto2 is not None:
            placeholder_rates[INSTRUMENT_B] = rates.get(int(crypto2), 0.0)

        # The exchange minimum order rules apply in the backtest as well.
        limits = resolve_order_limits(
            [crypto1, crypto2], getattr(self.market_data_repository, "get_currencies", None)
        )
        placeholder_limits = {INSTRUMENT_A: limits.get(int(crypto1))}
        if crypto2 is not None:
            placeholder_limits[INSTRUMENT_B] = limits.get(int(crypto2))
        return costs.with_spreads(placeholder_rates).with_order_limits(placeholder_limits), info

    @staticmethod
    def _cost_summary(run, costs, initial_capital):
        curve = run.equity_curve
        ending = float(curve[-1]["equity"]) if curve else float(initial_capital)
        return cost_summary(
            net_result=ending - float(initial_capital),
            fees=run.total_fees,
            slippage=run.total_slippage_cost,
            spread=run.total_spread_cost,
            closed_trades=run.closed_trades,
            initial_capital=initial_capital,
            start=curve[0]["timestamp"] if curve else None,
            end=curve[-1]["timestamp"] if curve else None,
            taker_fee_rate=costs.taker_fee_rate,
            slippage_rate=costs.slippage_rate,
            spread_rate=costs.spread_for(INSTRUMENT_A),
            # Opening and rollover fees of the shorts (6.2.2), already in fees.
            margin_fees=sum(fill.extra.get("margin_fee", 0.0) for fill in run.fills),
        )

    @staticmethod
    def _execution_metrics(run, costs):
        return {
            "total_slippage_cost": float(run.total_slippage_cost),
            "total_spread_cost": float(run.total_spread_cost),
            "taker_fee_rate": float(costs.taker_fee_rate),
            "slippage_rate": float(costs.slippage_rate),
            "spread_bps": float(costs.spread_for(INSTRUMENT_A) * 10_000.0),
            "spread_bps_b": float(costs.spread_for(INSTRUMENT_B) * 10_000.0),
            "execution_model": "event_driven_next_open",
            "skipped_orders_below_minimum": int(run.skipped_orders),
            "skipped_order_attempts": int(run.skipped_order_attempts),
            "first_skipped_order": run.first_skipped_order,
            "account_depleted_at": run.ruined_at,
        }

    def _backtest_range(
        self,
        principle,
        parameters,
        crypto1,
        crypto2,
        timeframe,
        start_date,
        end_date,
        costs,
        initial_capital,
        position_sizing,
        position_allocation,
        period_request,
        is_backtest,
        spread_info=None,
        loaded_frame=None,
    ):
        calculation_start_date = self._calculate_warmup_start(
            start_date=start_date,
            timeframe=timeframe,
            lookback=self._get_max_lookback(parameters),
        )

        if loaded_frame is not None:
            frame = self._slice_frame(principle, loaded_frame, calculation_start_date, end_date)
        else:
            frame = self._load_strategy_frame(
                principle, crypto1, crypto2, timeframe, calculation_start_date, end_date
            )

        strategy_result, hedge_ratio, intercept = run_strategy(principle, parameters, frame)

        run = self._simulate(
            principle,
            strategy_result,
            start_date,
            costs,
            initial_capital,
            position_sizing,
            position_allocation,
        )

        result = self._filter_requested_range(strategy_result, start_date, end_date)

        if result.empty:
            raise ValueError("No market data found in the requested date range.")

        if principle == StrategyPrinciple.PAIRS_TRADING:
            cointegration_pvalue = None
            if getattr(parameters, "use_cointegration", False):
                cointegration_pvalue = IndicatorService.calculate_cointegration_pvalue(result)

            formatted = self._format_pair_result(
                result, period_request, parameters, hedge_ratio, intercept,
                cointegration_pvalue, run.equity_curve, run.trades,
                is_backtest=is_backtest, initial_capital=initial_capital,
                active_bars=run.active_bars,
            )
        else:
            formatted = self._format_single_asset_result(
                result, period_request, parameters, run.equity_curve, run.trades,
                is_backtest=is_backtest, initial_capital=initial_capital,
                active_bars=run.active_bars,
            )

        formatted["metrics"].update(self._execution_metrics(run, costs))
        formatted["metrics"]["cost_summary"] = self._cost_summary(run, costs, initial_capital)
        if spread_info:
            formatted["metrics"]["spread_mode"] = spread_info.get("spread_mode")
            formatted["metrics"]["spread_details"] = spread_info.get("spreads")
        return formatted

    def preview_strategy(self, request, user_id: int):
        principle = request.principle

        if (
            request.start_date is not None
            and request.end_date is not None
            and request.start_date > request.end_date
        ):
            raise ValueError("start_date must be before or equal to end_date.")

        if principle == StrategyPrinciple.PAIRS_TRADING:
            if request.crypto2 is None:
                raise ValueError("Pairs Trading requires two cryptocurrencies.")
            if request.crypto1 == request.crypto2:
                raise ValueError("Pairs Trading requires two different cryptocurrencies.")

        user_settings = self.repository.get_settings(user_id=int(user_id)) or {}

        position_sizing = getattr(request, "position_sizing", "fixed")
        position_allocation = float(getattr(request, "position_allocation", 1.0))
        initial_capital = float(getattr(request, "initial_capital", self.STARTING_CAPITAL))
        costs, spread_info = self._with_spread(
            CostModel.from_settings(user_settings),
            user_settings,
            request.crypto1,
            getattr(request, "crypto2", None),
        )

        if request.timeframe in self.PREVIEW_CAPPED_TIMEFRAMES and request.start_date and request.end_date:
            end_ts = pd.to_datetime(request.end_date, utc=True)
            start_ts = pd.to_datetime(request.start_date, utc=True)
            max_span = TIMEFRAME_DELTAS[request.timeframe] * self.PREVIEW_MAX_CANDLES
            if end_ts - start_ts > max_span:
                request.start_date = (end_ts - max_span).to_pydatetime().replace(tzinfo=None)

        parameters = StrategyFactory.validate_parameters(principle, request.parameters)

        if principle not in {
            StrategyPrinciple.MEAN_REVERSION,
            StrategyPrinciple.TREND_FOLLOWING,
            StrategyPrinciple.RULE_BASED,
            StrategyPrinciple.PAIRS_TRADING,
        }:
            raise ValueError(f"Unsupported principle: {principle}")

        return self._backtest_range(
            principle=principle,
            parameters=parameters,
            crypto1=request.crypto1,
            crypto2=getattr(request, "crypto2", None),
            timeframe=request.timeframe,
            start_date=request.start_date,
            end_date=request.end_date,
            costs=costs,
            initial_capital=initial_capital,
            position_sizing=position_sizing,
            position_allocation=position_allocation,
            period_request=request,
            is_backtest=False,
            spread_info=spread_info,
        )

    def _calculate_signal_metrics(self, df):
        if df is None or df.empty:
            return {
                "total_signals": 0,
                "buy_count": 0,
                "sell_count": 0,
                "buy_signal_frequency": 0.0,
                "sell_signal_frequency": 0.0,
                "buy_percentage": 0.0,
                "sell_percentage": 0.0
            }

        if "signal" not in df.columns:
            return {
                "total_signals": 0,
                "buy_count": 0,
                "sell_count": 0,
                "buy_signal_frequency": 0.0,
                "sell_signal_frequency": 0.0,
                "buy_percentage": 0.0,
                "sell_percentage": 0.0
            }

        signals = (
            df["signal"]
            .fillna("hold")
            .astype(str)
            .str.strip()
            .str.lower()
        )

        buy_mask = signals == "buy"
        sell_mask = signals == "sell"

        buy_count = int(buy_mask.sum())
        sell_count = int(sell_mask.sum())

        total_signals = buy_count + sell_count

        if total_signals > 0:
            buy_signal_frequency = (
                buy_count / total_signals
            ) * 100.0

            sell_signal_frequency = (
                sell_count / total_signals
            ) * 100.0
        else:
            buy_signal_frequency = 0.0
            sell_signal_frequency = 0.0

        # Order size is fixed by the execution rules: every BUY uses the
        # configured allocation, and every SELL closes the full position.
        buy_percentage = 100.0 if buy_count > 0 else 0.0
        sell_percentage = 100.0 if sell_count > 0 else 0.0

        return {
            "total_signals": total_signals,

            "buy_count": buy_count,

            "sell_count": sell_count,

            "buy_signal_frequency": float(
                buy_signal_frequency
            ),

            "sell_signal_frequency": float(
                sell_signal_frequency
            ),

            "buy_percentage": float(
                buy_percentage
            ),

            "sell_percentage": float(
                sell_percentage
            )
        }

    def _format_single_asset_result(self, df, request, parameters, equity_curve, trades=None, is_backtest=False, initial_capital=10000.0, active_bars=0):
        equity_metrics = self._calculate_equity_metrics(equity_curve, trades, initial_capital=initial_capital, active_bars=active_bars, timeframe=getattr(request, "timeframe", None))
        signal_metrics = self._calculate_signal_metrics(df)

        if is_backtest:
            data = []
            if len(equity_curve) > 2000:
                step = max(1, len(equity_curve) // 2000)
                sampled_curve = equity_curve[::step]
                if sampled_curve[-1]["timestamp"] != equity_curve[-1]["timestamp"]:
                    sampled_curve.append(equity_curve[-1])
                equity_curve = sampled_curve
        else:
            columns_to_keep = ["timestamp", "open", "high", "low", "close", "volume", "signal"]
            if "trend" in df.columns:
                columns_to_keep.append("trend")
                
            # Allow any requested indicators to be passed back to the frontend
            possible_indicators = [
                "bb_middle", "bb_upper", "bb_lower", "rsi", "z_score", "vwap", 
                "trend_sma", "short_ma", "long_ma", "triple_ma_fast", "triple_ma_medium", 
                "triple_ma_slow", "macd", "macd_signal", "macd_histogram", "adx", 
                "plus_di", "minus_di", "donchian_upper", "donchian_lower", "donchian_middle", 
                "atr_upper", "atr_lower", "ma_exit_line"
            ]
            for col in possible_indicators:
                if col in df.columns:
                    columns_to_keep.append(col)

            export_cols = [c for c in columns_to_keep if c in df.columns]
            export_df = df[export_cols].copy()
            export_df["timestamp"] = export_df["timestamp"].apply(lambda x: x.isoformat())
            export_df = export_df.replace({np.nan: None})
            data = export_df.to_dict(orient="records")

        return {
            "principle": request.principle.value if hasattr(request.principle, "value") else request.principle,
            "crypto1": request.crypto1,
            "crypto2": getattr(request, "crypto2", None),
            "timeframe": request.timeframe,
            "start_date": request.start_date.isoformat() if request.start_date is not None else None,
            "end_date": request.end_date.isoformat() if request.end_date is not None else None,
            "parameters": self._get_enabled_parameters(request.principle, parameters),
            "metrics": {
                **equity_metrics,
                **signal_metrics,
                "currency": self._quote_currency(request.crypto1),
            },
            "data": data,
            "equity_curve": equity_curve,
            "trades": trades or []
        }
        
    def _format_pair_result(self, df, request, parameters, hedge_ratio, intercept, cointegration_pvalue, equity_curve, trades=None, is_backtest=False, initial_capital=10000.0, active_bars=0):
        equity_metrics = self._calculate_equity_metrics(equity_curve, trades, initial_capital=initial_capital, active_bars=active_bars, timeframe=getattr(request, "timeframe", None))

        if is_backtest:
            data = []
            if len(equity_curve) > 2000:
                step = max(1, len(equity_curve) // 2000)
                sampled_curve = equity_curve[::step]
                if sampled_curve[-1]["timestamp"] != equity_curve[-1]["timestamp"]:
                    sampled_curve.append(equity_curve[-1])
                equity_curve = sampled_curve
        else:
            use_zscore = getattr(parameters, "use_zscore", False)
            use_stop = getattr(parameters, "use_stop_loss", False)

            export_df = df.copy()
            export_df["timestamp"] = export_df["timestamp"].apply(lambda x: x.isoformat())

            if use_zscore and "z_score" in export_df.columns:
                export_df["upper_band"] = getattr(parameters, "zscore_short_entry", None)
                export_df["lower_band"] = getattr(parameters, "zscore_long_entry", None)
                export_df["exit_band"] = getattr(parameters, "zscore_exit", None)
            else:
                export_df["upper_band"] = None
                export_df["lower_band"] = None
                export_df["exit_band"] = None

            if use_stop and hasattr(parameters, "zscore_stop_loss"):
                export_df["stop_upper"] = float(getattr(parameters, "zscore_stop_loss", 3.5))
                export_df["stop_lower"] = -float(getattr(parameters, "zscore_stop_loss", 3.5))
            else:
                export_df["stop_upper"] = None
                export_df["stop_lower"] = None

            for col in ["spread", "normalized_a", "normalized_b", "z_score", "rolling_correlation", "cointegration_pvalue"]:
                if col not in export_df.columns:
                    export_df[col] = None

            columns_to_keep = [
                "timestamp", "close_a", "close_b", "normalized_a", "normalized_b", 
                "spread", "z_score", "rolling_correlation", 
                "upper_band", "lower_band", "exit_band", "stop_upper", "stop_lower", "signal",
                "cointegration_pvalue",
            ]

            export_df = export_df[columns_to_keep]
            export_df = export_df.replace({np.nan: None})
            data = export_df.to_dict(orient="records")

        latest_correlation = None
        if getattr(parameters, "use_correlation", False) and len(df) > 0 and "rolling_correlation" in df.columns:
            val = df["rolling_correlation"].iloc[-1]
            if pd.notna(val):
                latest_correlation = float(val)

        # Rolling cointegration (the values the filter actually used).
        latest_cointegration_pvalue = None
        cointegrated_percentage = None
        if "cointegration_pvalue" in df.columns:
            rolling_pvalues = pd.to_numeric(df["cointegration_pvalue"], errors="coerce").dropna()
            if not rolling_pvalues.empty:
                threshold = float(getattr(parameters, "cointegration_pvalue_threshold", 0.05))
                latest_cointegration_pvalue = float(rolling_pvalues.iloc[-1])
                cointegrated_percentage = float((rolling_pvalues <= threshold).mean() * 100.0)

        return {
            "principle": request.principle.value if hasattr(request.principle, "value") else request.principle,
            "crypto1": request.crypto1,
            "crypto2": request.crypto2,
            "timeframe": request.timeframe,
            "start_date": request.start_date.isoformat() if request.start_date is not None else None,
            "end_date": request.end_date.isoformat() if request.end_date is not None else None,
            "parameters": self._get_enabled_parameters(request.principle, parameters),
            "metrics": {
                "hedge_ratio": float(hedge_ratio) if hedge_ratio is not None else None,
                "intercept": float(intercept) if intercept is not None else None,
                "rolling_correlation": latest_correlation,
                "cointegration_pvalue": float(cointegration_pvalue) if cointegration_pvalue is not None else None,
                "latest_cointegration_pvalue": latest_cointegration_pvalue,
                "cointegrated_percentage": cointegrated_percentage,
                **equity_metrics,
                "currency": self._quote_currency(request.crypto1),
            },
            "data": data,
            "equity_curve": equity_curve,
            "trades": trades or []
        }
        
    def run_backtest(self, request, user_id: int):
        saved_strategy = self.repository.get_strategy_by_id(request.strategy_id)

        if not saved_strategy:
            raise ValueError("Strategy not found.")

        if int(saved_strategy.user_id) != int(user_id):
            raise PermissionError("You do not have access to this strategy.")

        principle = saved_strategy.principle
        parameters = StrategyFactory.validate_parameters(principle, saved_strategy.parameters)

        crypto1 = saved_strategy.crypto1
        crypto2 = saved_strategy.crypto2
        timeframe = saved_strategy.timeframe

        request.train_end_date = self._cap_end_date(request.train_end_date, request.train_start_date)
        request.test_end_date = self._cap_end_date(request.test_end_date, request.test_start_date)

        if request.train_start_date >= request.train_end_date:
            raise ValueError(
                "Training start date must be before training end date."
            )

        if request.test_start_date >= request.test_end_date:
            raise ValueError(
                "Testing start date must be before testing end date."
            )

        if request.train_end_date > request.test_start_date:
            raise ValueError(
                "Training and testing periods may not overlap."
            )

        if principle == StrategyPrinciple.PAIRS_TRADING:
            if crypto2 is None:
                raise ValueError(
                    "Pairs Trading requires two cryptocurrencies."
                )

            if crypto1 == crypto2:
                raise ValueError(
                    "Pairs Trading requires two different cryptocurrencies."
                )
        # Fees and slippage of the strategy's owner (same source as paper and live trading).
        user_settings = self.repository.get_settings(
            user_id=int(saved_strategy.user_id)
        ) or {}
        
        position_sizing = getattr(request, "position_sizing", "fixed")
        position_allocation = float(getattr(request, "position_allocation", 1.0))
        initial_capital = float(getattr(request, "initial_capital", self.STARTING_CAPITAL))
        maker_fee = maker_fee_percent(user_settings, "maker_fee", "makerFee") / 100.0
        taker_fee = taker_fee_percent(user_settings, "taker_fee", "takerFee") / 100.0
        slippage_rate = float(user_settings.get("slippage", 0.0)) / 100.0

        # Spreads/order limits and the candles are fetched once for the whole
        # range (warmup before training start up to testing end); each period
        # then takes its own slice. Every period still runs the strategy on
        # its own candles and warmup, so the results equal separate runs.
        costs, spread_info = self._with_spread(
            CostModel(taker_fee_rate=float(taker_fee), slippage_rate=float(slippage_rate)),
            user_settings,
            crypto1,
            crypto2,
        )
        loaded_frame = self._load_strategy_frame(
            principle,
            crypto1,
            crypto2,
            timeframe,
            self._calculate_warmup_start(
                start_date=request.train_start_date,
                timeframe=timeframe,
                lookback=self._get_max_lookback(parameters),
            ),
            request.test_end_date,
        )

        period_settings = dict(
            principle=principle,
            parameters=parameters,
            crypto1=crypto1,
            crypto2=crypto2,
            timeframe=timeframe,
            position_sizing=position_sizing,
            position_allocation=position_allocation,
            initial_capital=initial_capital,
            costs=costs,
            spread_info=spread_info,
            loaded_frame=loaded_frame,
        )

        train_result = self._run_backtest_period(
            start_date=request.train_start_date,
            end_date=request.train_end_date,
            **period_settings,
        )

        test_result = self._run_backtest_period(
            start_date=request.test_start_date,
            end_date=request.test_end_date,
            **period_settings,
        )

        combined_result = self._run_backtest_period(
            start_date=request.train_start_date,
            end_date=request.test_end_date,
            **period_settings,
        )

        result_snapshot = {
            "training": train_result,
            "testing": test_result,
            "combined": combined_result
        }

        all_trades = combined_result.get("trades") or []

        backtest_id = self.backtest_repository.save_backtest_execution(
            strategy_id=request.strategy_id,
            crypto1=crypto1,
            crypto2=crypto2,
            start_time=request.train_start_date,
            end_time=request.test_end_date,
            parameters=self._get_enabled_parameters(
                principle,
                parameters
            ),
            trades=all_trades,
            initial_capital=initial_capital,
            position_sizing=position_sizing,
            position_allocation=position_allocation,
            maker_fee=maker_fee,
            taker_fee=taker_fee,
            slippage_rate=slippage_rate,
            result_snapshot=result_snapshot
        )
        # Paper and live sessions of this strategy trade with the sizing of its last backtest.
        self.repository.set_position_settings(int(saved_strategy.id), position_sizing, position_allocation)

        return {
            "backtest_id": backtest_id,
            "strategy": {
                "id": saved_strategy.id,
                "title": saved_strategy.title,
                "principle": saved_strategy.principle.value,
                "principle_title": saved_strategy.principle.value,
            },
            "parameters": self._get_enabled_parameters(
                principle,
                parameters
            ),
            "settings": {
                "initial_capital": initial_capital,
                "position_sizing": position_sizing,
                "position_allocation": position_allocation,
                "maker_fee": maker_fee,
                "taker_fee": taker_fee,
                "slippage_rate": slippage_rate,
                "spread_mode": combined_result["metrics"].get("spread_mode"),
                "spread_details": combined_result["metrics"].get("spread_details"),
            },
            "training": train_result,
            "testing": test_result,
            "combined": combined_result
        }
    
    def _run_backtest_period(
        self,
        principle,
        parameters,
        crypto1,
        crypto2,
        timeframe,
        start_date,
        end_date,
        position_sizing="fixed",
        position_allocation=1.0,
        initial_capital=10000.0,
        maker_fee=0.0,
        taker_fee=0.0,
        slippage_rate=0.0,
        user_settings=None,
        costs=None,
        spread_info=None,
        loaded_frame=None,
    ):
        # maker_fee is kept for the stored settings; signals are executed as
        # market orders, so only the taker fee is charged.
        if costs is None:
            costs, spread_info = self._with_spread(
                CostModel(taker_fee_rate=float(taker_fee), slippage_rate=float(slippage_rate)),
                user_settings or {},
                crypto1,
                crypto2,
            )

        period_request = type("BacktestPeriod", (), {
            "principle": principle, "crypto1": crypto1, "crypto2": crypto2,
            "timeframe": timeframe, "start_date": start_date, "end_date": end_date
        })()

        return self._backtest_range(
            principle=principle,
            parameters=parameters,
            crypto1=crypto1,
            crypto2=crypto2,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            costs=costs,
            initial_capital=initial_capital,
            position_sizing=position_sizing,
            position_allocation=position_allocation,
            period_request=period_request,
            is_backtest=True,
            spread_info=spread_info,
            loaded_frame=loaded_frame,
        )

    # ------------------------------------------------------------------
    # Slippage sensitivity analysis
    # ------------------------------------------------------------------
    DEFAULT_SENSITIVITY_BPS = (0, 5, 10, 25, 50, 100)

    @staticmethod
    def _break_even_bps(rows):
        # Smallest slippage (bps) at which the total return drops to zero,
        # by linear interpolation between the tested values. None when the
        # strategy already loses at the lowest tested level, or still wins
        # at the highest.
        ordered = sorted(rows, key=lambda row: row["slippage_bps"])
        if not ordered:
            return None
        if ordered[0]["total_return_percentage"] <= 0:
            return None

        for previous, current in zip(ordered, ordered[1:]):
            r0 = previous["total_return_percentage"]
            r1 = current["total_return_percentage"]
            if r0 > 0 >= r1:
                b0, b1 = previous["slippage_bps"], current["slippage_bps"]
                if r0 == r1:
                    return float(b1)
                return float(b0 + (b1 - b0) * r0 / (r0 - r1))
        return None

    @staticmethod
    def _depleted_at(run, metrics, initial_capital):
        # Moment the account was used up: either the equity reached zero, or
        # it became too small for the exchange minimum order, after which no
        # trade can be opened and the result no longer changes.
        if run.ruined_at:
            return run.ruined_at
        ending = float(metrics.get("ending_capital") or 0.0)
        if run.first_skipped_order and ending < 0.01 * float(initial_capital):
            return run.first_skipped_order.get("timestamp")
        return None

    def slippage_sensitivity(self, request, user_id: int):
        # Run the same backtest with several slippage assumptions. The
        # strategy is computed once; only the execution costs differ.
        saved_strategy = self.repository.get_strategy_by_id(request.strategy_id)

        if not saved_strategy:
            raise ValueError("Strategy not found.")

        if int(saved_strategy.user_id) != int(user_id):
            raise PermissionError("You do not have access to this strategy.")

        request.end_date = self._cap_end_date(request.end_date, request.start_date)

        if request.start_date >= request.end_date:
            raise ValueError("Start date must be before end date.")

        principle = saved_strategy.principle
        parameters = StrategyFactory.validate_parameters(principle, saved_strategy.parameters)

        user_settings = self.repository.get_settings(user_id=int(saved_strategy.user_id)) or {}
        base_costs, spread_info = self._with_spread(
            CostModel.from_settings(user_settings),
            user_settings,
            saved_strategy.crypto1,
            saved_strategy.crypto2,
        )
        current_bps = round(base_costs.slippage_rate * 10_000, 4)

        bps_values = sorted({
            round(float(value), 4)
            for value in (request.slippage_bps or self.DEFAULT_SENSITIVITY_BPS)
        } | {current_bps})

        initial_capital = float(request.initial_capital)
        position_sizing = request.position_sizing
        position_allocation = float(request.position_allocation)

        calculation_start_date = self._calculate_warmup_start(
            start_date=request.start_date,
            timeframe=saved_strategy.timeframe,
            lookback=self._get_max_lookback(parameters),
        )

        frame = self._load_strategy_frame(
            principle,
            saved_strategy.crypto1,
            saved_strategy.crypto2,
            saved_strategy.timeframe,
            calculation_start_date,
            request.end_date,
        )

        strategy_result, _, _ = run_strategy(principle, parameters, frame)

        rows = []
        for bps in bps_values:
            costs = base_costs.with_slippage_bps(bps)
            run = self._simulate(
                principle,
                strategy_result,
                request.start_date,
                costs,
                initial_capital,
                position_sizing,
                position_allocation,
            )
            metrics = self._calculate_equity_metrics(
                run.equity_curve,
                run.trades,
                initial_capital=initial_capital,
                active_bars=run.active_bars,
                timeframe=saved_strategy.timeframe,
            )
            rows.append({
                "slippage_bps": bps,
                "slippage_percentage": bps / 100.0,
                "is_current_setting": abs(bps - current_bps) < 1e-9,
                "total_return_percentage": float(metrics["total_return_percentage"]),
                "total_return": float(metrics["total_return"]),
                "ending_capital": float(metrics["ending_capital"]),
                "max_drawdown_percentage": float(metrics["max_drawdown_percentage"]),
                "sharpe_ratio": float(metrics["sharpe_ratio"] or 0.0),
                "win_rate": float(metrics["win_rate"] or 0.0),
                "profit_factor": metrics["profit_factor"],
                "number_of_trades": int(metrics["number_of_trades"]),
                "total_fees": float(run.total_fees),
                "total_slippage_cost": float(run.total_slippage_cost),
                "depleted_at": self._depleted_at(run, metrics, initial_capital),
            })

        return {
            "strategy_id": saved_strategy.id,
            "strategy_title": saved_strategy.title,
            "timeframe": saved_strategy.timeframe,
            "start_date": request.start_date.isoformat(),
            "end_date": request.end_date.isoformat(),
            "taker_fee_percentage": base_costs.taker_fee_rate * 100.0,
            "spread_mode": spread_info.get("spread_mode"),
            "spread_details": spread_info.get("spreads"),
            "current_slippage_bps": current_bps,
            "break_even_slippage_bps": self._break_even_bps(rows),
            "unprofitable_at_lowest": bool(rows) and min(
                rows, key=lambda row: row["slippage_bps"]
            )["total_return_percentage"] <= 0,
            "results": rows,
        }
