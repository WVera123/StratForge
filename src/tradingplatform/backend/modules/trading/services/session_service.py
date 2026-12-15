
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import pandas as pd

from modules.market_data.repositories.market_data_repo import MarketDataRepository
from modules.strategy.repositories.strategy_repo import StrategyRepository
from modules.strategy.schemas.strategy import StrategyPrinciple
from strategies.strategy_factory import StrategyFactory

from modules.trading.repositories.session_repo import TradingSessionRepository
from modules.trading.services.execution_service import SessionExecutionService
from modules.trading.services.portfolio_service import SessionPortfolioService
from modules.trading.services.analytics import SessionAnalytics

from modules.execution.costs import maker_fee_percent, taker_fee_percent
from modules.execution.fill_model import MAX_QUOTE_AGE_SECONDS
from modules.execution.models import Quote
from modules.execution.spread import resolve_spreads
from modules.execution.order_limits import check_same_quote, resolve_order_limits
from modules.execution.signals import (
    TIMEFRAME_DELTAS,
    candles_to_frame,
    pair_frame,
    run_strategy,
    state_to_signal,
    target_states,
    warmup_start as shared_warmup_start,
)


logger = logging.getLogger(__name__)


class TradingSessionService:
    def __init__(
        self,
        repository=None,
        strategy_repository=None,
        market_data_repository=None,
        execution_service=None,
        portfolio_service=None,
    ):
        self.repository = repository or TradingSessionRepository()
        self.strategy_repository = strategy_repository or StrategyRepository()
        self.market_data_repository = market_data_repository or MarketDataRepository()
        self.portfolio_service = portfolio_service or SessionPortfolioService(
            self.repository,
            currencies_fn=getattr(self.market_data_repository, "get_currencies", None),
        )
        self.execution_service = execution_service or SessionExecutionService(
            self.repository,
            self.portfolio_service,
            currencies_fn=getattr(self.market_data_repository, "get_currencies", None),
        )
        self.analytics = SessionAnalytics(
            self.repository,
            self.market_data_repository,
        )
        # In the market-data worker this returns the live in-memory quote;
        # otherwise (API process) quotes are read from market_quotes.
        self.quote_provider = None

    def set_quote_provider(self, provider):
        self.quote_provider = provider

    def _spread_rates(self, session: dict, *instrument_ids) -> dict[int, float]:
        # Estimated spread per instrument, used only when no fresh bid/ask
        # is available - the same estimate the backtest uses.
        rates, _ = resolve_spreads(
            session.get("settings") or {},
            [int(i) for i in instrument_ids if i is not None],
            getattr(self.market_data_repository, "get_spread_estimate", None),
        )
        return rates

    def _get_quote(self, instrument_id: int) -> Quote | None:
        # Latest best bid/ask, or None when no fresh quote is available
        # (the order is then filled at the candle price).
        data = None
        if self.quote_provider is not None:
            try:
                data = self.quote_provider(int(instrument_id))
            except Exception:
                logger.exception("Quote provider failed")
        if data is None:
            try:
                data = self.market_data_repository.get_latest_quote(int(instrument_id))
            except Exception:
                logger.exception("Could not read the latest quote")
                data = None

        quote = Quote.from_mapping(data)
        if quote is None or quote.timestamp is None:
            return None

        age = (datetime.now(timezone.utc) - self._utc(quote.timestamp)).total_seconds()
        if age > MAX_QUOTE_AGE_SECONDS:
            logger.warning(
                "Ignoring stale quote for instrument %s (%.0f s old)",
                instrument_id,
                age,
            )
            return None
        return quote

    @staticmethod
    def _utc(value) -> datetime:
        result = pd.Timestamp(value).to_pydatetime()

        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)

        return result.astimezone(timezone.utc)

    @staticmethod
    def _strategy_dict(strategy) -> dict:
        if hasattr(strategy, "to_dict"):
            return strategy.to_dict()

        return dict(strategy)

    def _check_minimum_order(self, principle, strategy_data: dict, settings: dict) -> None:
        # Refuse a session whose orders would always be below the exchange
        # minimum (research document 6.2.3); it would otherwise never trade.
        # Same defaults as the repository (capital) and the execution service (allocation).
        capital = settings.get("initialCapital", settings.get("initial_capital", 10000))
        allocation = settings.get("positionAllocation", settings.get("position_allocation", 1.0))
        order_value = float(10000 if capital is None else capital) * float(1.0 if allocation is None else allocation)
        instruments = [strategy_data.get("crypto1")]

        if principle == StrategyPrinciple.PAIRS_TRADING:
            # Each leg gets part of the allocation; half is the estimate for a
            # hedge ratio of 1. Other ratios are caught per order.
            order_value /= 2.0
            instruments.append(strategy_data.get("crypto2"))

        limits = resolve_order_limits(instruments, getattr(self.market_data_repository, "get_currencies", None))

        for instrument_id in instruments:
            if instrument_id is None:
                continue

            rules = limits[int(instrument_id)]
            price = 0.0
            try:
                candle = self.repository.get_latest_market_candle(int(instrument_id), strategy_data["timeframe"])
                price = float(candle["close"]) if candle else 0.0
            except Exception:
                logger.exception("Could not read the latest price for the minimum order check")

            minimum = rules.minimum_value(price)

            if order_value < minimum:
                raise ValueError(
                    f"The order size ({order_value:.2f}) is below the exchange minimum order of "
                    f"{minimum:.2f} for this pair. Increase the initial capital or the position "
                    "allocation in the settings."
                )

    def _session_settings(self, user_id: int, strategy_data: dict) -> dict:
        # Capital, fees and slippage come from the user's settings. Position
        # sizing and allocation come from the strategy, as saved with its last
        # backtest, so paper and live trading size orders like the backtest.
        settings = self._normalize_settings(self.strategy_repository.get_settings(user_id=user_id))
        if strategy_data.get("position_allocation") is not None:
            settings["positionAllocation"] = float(strategy_data["position_allocation"])
        if strategy_data.get("position_sizing"):
            settings["positionSizing"] = str(strategy_data["position_sizing"])
        return settings

    @staticmethod
    def _normalize_settings(raw: dict) -> dict:
        raw = raw or {}

        initial_capital = raw.get(
            "initial_capital",
            raw.get("initialCapital", 10000),
        )
        # Stored as a percentage (0-100). Default: 100% of capital.
        position_allocation = raw.get(
            "position_allocation",
            raw.get("positionAllocation", 100.0),
        )

        return {
            "initialCapital": float(
                10000 if initial_capital is None else initial_capital
            ),
            "takerFee": taker_fee_percent(raw, "taker_fee", "takerFee"),
            "makerFee": maker_fee_percent(raw, "maker_fee", "makerFee"),
            "slippage": float(raw.get("slippage", 0) or 0),
            "positionSizing": str(
                raw.get("position_sizing", raw.get("positionSizing", "fixed"))
                or "fixed"
            ),
            "positionAllocation": float(
                100.0 if position_allocation is None else position_allocation
            ) / 100.0,
            "spreadMode": str(raw.get("spread_mode", raw.get("spreadMode", "observed")) or "observed"),
            "spread": float(raw.get("spread", 0) or 0),
        }
        
    @classmethod
    def _session_start(cls, session: dict) -> datetime:
        value = session.get("created_at") or session.get("started_at")

        if not value:
            raise ValueError(
                "This trading session has no creation timestamp."
            )

        return cls._utc(value)

    @classmethod
    def _warmup_start(cls, session: dict, parameters) -> datetime:
        #Fixed start of the data window used to run the strategy.

        #The window is anchored to the session start (not a rolling window),
        #so the strategy's internal state machine always starts from the same
        #candle. This keeps live signals, chart signals and the backtest
        #interpretation consistent with each other.

        return shared_warmup_start(
            cls._session_start(session),
            session["timeframe"],
            parameters,
        )

    @staticmethod
    def _implied_state(result, principle, session_start):
        # Position the strategy wants after the last candle (shared logic,
        # identical to how the backtest interprets signals).
        states, sources = target_states(result, principle, session_start)
        if len(states) == 0:
            return 0, None
        return int(states[-1]), sources[-1]

    @staticmethod
    def _state_to_signal(state, source, principle) -> str:
        return state_to_signal(state, source, principle)

    def get_session_chart_data(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:

        session = self.get_session(session_id, user_id)

        created_at = self._session_start(session)
        timeframe = session["timeframe"]

        if timeframe not in TIMEFRAME_DELTAS:
            raise ValueError(
                "Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d."
            )

        principle = StrategyPrinciple(session["principle"])

        # Validate the parameters stored with the session.
        parameters = StrategyFactory.validate_parameters(
            principle,
            session.get("parameters") or {},
        )

        # Indicators need historical candles to calculate their initial values.
        # These candles are used for calculations but will not be displayed.
        # Same window as live signal calculation, so the chart shows the
        # signals that were actually traded.
        warmup_start = self._warmup_start(session, parameters)

        # A stopped session ends at stopped_at; active and paused sessions are charted through the current time.
        end_date = (
            self._utc(session["stopped_at"])
            if session.get("stopped_at")
            else datetime.now(timezone.utc)
        )

        instrument1 = int(session["instrument_id"])
        instrument2 = session.get("instrument2_id")

        def load_market_data(instrument_id: int) -> pd.DataFrame:
            rows = (
                self.market_data_repository.get_market_data_one_currency(
                    crypto=instrument_id,
                    timeframe=timeframe,
                    start_date=warmup_start,
                    end_date=end_date,
                )
            )

            return candles_to_frame(rows)

        # Single-asset strategies

        if principle != StrategyPrinciple.PAIRS_TRADING:
            frame = load_market_data(instrument1)

            if frame.empty:
                return {
                    "session_id": session_id,
                    "created_at": created_at.isoformat(),
                    "principle": principle.value,
                    "timeframe": timeframe,
                    "data": [],
                }

            result, _, _ = run_strategy(principle, parameters, frame)

            if result is None or result.empty:
                chart_data = pd.DataFrame()
            else:
                chart_data = result.copy()

        # Pairs Trading

        else:
            if instrument2 is None:
                raise ValueError(
                    "Pairs Trading requires two instruments."
                )

            instrument2 = int(instrument2)

            data_a = load_market_data(instrument1)
            data_b = load_market_data(instrument2)

            if data_a.empty or data_b.empty:
                return {
                    "session_id": session_id,
                    "created_at": created_at.isoformat(),
                    "principle": principle.value,
                    "timeframe": timeframe,
                    "data": [],
                }

            # Keep the primary instrument's OHLCV data for the candlestick chart, while using both close prices for the strategy.
            primary_data = data_a[
                [
                    "timestamp",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                ]
            ].copy()

            merged = pair_frame(data_a, data_b)

            if merged.empty:
                return {
                    "session_id": session_id,
                    "created_at": created_at.isoformat(),
                    "principle": principle.value,
                    "timeframe": timeframe,
                    "data": [],
                }

            strategy_result = run_strategy(principle, parameters, merged)

            if isinstance(strategy_result, tuple):
                result, hedge_ratio, intercept = strategy_result
            else:
                result = strategy_result
                hedge_ratio = None
                intercept = None

            if result is None or result.empty:
                chart_data = pd.DataFrame()
            else:
                # Add the primary instrument's OHLCV columns to the strategy result. This lets the chart display normal candlesticks alongside the strategy indicators.
                chart_data = pd.merge(
                    primary_data,
                    result,
                    on="timestamp",
                    how="inner",
                    suffixes=("", "_strategy"),
                )

                # Avoid duplicate OHLCV columns if the strategy result already contains them.
                for column in (
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                ):
                    strategy_column = f"{column}_strategy"

                    if strategy_column in chart_data.columns:
                        chart_data = chart_data.drop(
                            columns=[strategy_column]
                        )

                # The strategy returns a per-candle hedge ratio; only fill
                # the column when it is missing.
                if hedge_ratio is not None and "hedge_ratio" not in chart_data.columns:
                    chart_data["hedge_ratio"] = float(hedge_ratio)

                if intercept is not None and "intercept" not in chart_data.columns:
                    chart_data["intercept"] = float(intercept)

        # Filter to the actual session start

        if chart_data.empty:
            filtered_data = chart_data
        else:
            chart_data["timestamp"] = pd.to_datetime(
                chart_data["timestamp"],
                utc=True,
            )

            filtered_data = chart_data[
                chart_data["timestamp"] >= pd.Timestamp(created_at)
            ].copy()

            filtered_data = (
                filtered_data.sort_values("timestamp")
                .reset_index(drop=True)
            )
            
        # Convert DataFrame values into JSON-safe values

        def serialize_value(value):
            if value is None:
                return None

            if isinstance(value, pd.Timestamp):
                if pd.isna(value):
                    return None

                return value.isoformat()

            if hasattr(value, "item"):
                value = value.item()

            if isinstance(value, datetime):
                return self._utc(value).isoformat()

            if pd.isna(value):
                return None

            if isinstance(value, float):
                if not pd.notna(value):
                    return None

            return value

        records = []

        for record in filtered_data.to_dict(orient="records"):
            serialized_record = {
                key: serialize_value(value)
                for key, value in record.items()
            }

            # Ensure the timestamp is consistently UTC ISO format.
            if serialized_record.get("timestamp") is not None:
                serialized_record["timestamp"] = (
                    pd.Timestamp(
                        serialized_record["timestamp"]
                    )
                    .tz_convert("UTC")
                    .isoformat()
                )

            records.append(serialized_record)

        return {
            "session_id": session_id,
            "created_at": created_at.isoformat(),
            "principle": principle.value,
            "timeframe": timeframe,
            "instrument_id": instrument1,
            "instrument2_id": instrument2,
            "parameters": session.get("parameters") or {},
            "data": records,
        }

    def create_session(self, user_id: int, strategy_id: int) -> dict:
        strategy = self.strategy_repository.get_strategy_by_id(strategy_id)

        if strategy is None:
            raise ValueError("Strategy was not found.")

        strategy_data = self._strategy_dict(strategy)

        if int(strategy_data["user_id"]) != int(user_id):
            raise PermissionError(
                "You do not have permission to trade this strategy."
            )

        principle = strategy_data["principle"]
        principle_enum = (
            principle
            if isinstance(principle, StrategyPrinciple)
            else StrategyPrinciple(principle)
        )

        if (
            principle_enum == StrategyPrinciple.PAIRS_TRADING
            and not strategy_data.get("crypto2")
        ):
            raise ValueError("Pairs Trading requires two instruments.")

        if principle_enum == StrategyPrinciple.PAIRS_TRADING:
            check_same_quote(
                [strategy_data.get("crypto1"), strategy_data.get("crypto2")],
                getattr(self.market_data_repository, "get_currencies", None),
            )

        if strategy_data["timeframe"] not in TIMEFRAME_DELTAS:
            raise ValueError("Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d.")

        # Validate parameters at session creation, not on the first live candle.
        StrategyFactory.validate_parameters(
            principle_enum,
            strategy_data.get("parameters") or {},
        )

        settings = self._session_settings(user_id, strategy_data)

        if settings["initialCapital"] <= 0:
            raise ValueError("Initial capital must be greater than zero.")

        if not 0 < settings["positionAllocation"] <= 1:
            raise ValueError(
                f"Position allocation must be greater than 0 and at most 1."
            )

        if settings["positionSizing"] not in {"fixed", "compounding"}:
            raise ValueError(
                "Position sizing must be 'fixed' or 'compounding'."
            )

        self._check_minimum_order(principle_enum, strategy_data, settings)

        return self.repository.create_session(
            user_id=user_id,
            strategy=strategy_data,
            settings=settings,
        )

    def rerun_session(self, session_id: int, user_id: int) -> dict:
        # "Run again": a stopped session stays a frozen result. This starts a new
        # session with the same strategy, the parameters it ran with and the same
        # settings snapshot, linked to the stopped session through parent_session_id.
        previous = self.get_session(session_id, user_id)

        if previous["status"] != "stopped":
            raise ValueError("Only stopped sessions can be run again.")

        principle = StrategyPrinciple(previous["principle"])
        parameters = previous.get("parameters") or {}
        StrategyFactory.validate_parameters(principle, parameters)

        settings = dict(previous.get("settings") or {})
        if not settings:
            settings = self._normalize_settings(
                self.strategy_repository.get_settings(user_id=user_id)
            )

        strategy_data = {
            "id": previous["strategy_id"],
            "timeframe": previous["timeframe"],
            "crypto1": previous["instrument_id"],
            "crypto2": previous.get("instrument2_id"),
            "principle": previous["principle"],
        }

        self._check_minimum_order(principle, strategy_data, settings)

        return self.repository.create_session(
            user_id=user_id,
            strategy=strategy_data,
            settings=settings,
            parameters=parameters,
            parent_session_id=int(previous["id"]),
        )

    def get_session(
        self,
        session_id: int,
        user_id: int | None = None,
    ) -> dict:
        session = self.repository.get_session(session_id, user_id)

        if session is None:
            raise ValueError("Trading session was not found.")

        return session

    def list_sessions(
        self,
        user_id: int,
        status: str | None = None,
        include_shadows: bool = False,
    ) -> list[dict]:
        return self.repository.list_sessions(user_id, status, include_shadows=include_shadows)

    def get_session_details(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:
        session = self.get_session(session_id, user_id)

        analytics = self.analytics.build(session)

        logger.info(
            "Trading session analytics | session=%s | performance=%s | equity_points=%s",
            session_id,
            analytics.get("performance"),
            len(analytics.get("equity_curve", [])),
        )

        positions = self.repository.get_positions(session_id)
        orders = self.repository.list_orders(session_id)
        trades = self.repository.list_trades(session_id)
        activity = self.repository.get_session_activity(session_id)
        skipped_orders = self.repository.get_skipped_orders(session_id)

        return {
            "session": session,
            "positions": positions,
            "orders": orders,
            "trades": trades,
            "activity": activity,
            "skipped_orders": skipped_orders,
            "performance": analytics["performance"],
            "equity_curve": analytics["equity_curve"],
            "analytics_updated_at": analytics["analytics_updated_at"],
        }
        
    def pause_session(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:
        session = self.get_session(session_id, user_id)

        if session["status"] != "running":
            raise ValueError("Only running sessions can be paused.")

        return self.repository.update_session_status(
            session_id,
            "paused",
        )

    def resume_session(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:
        session = self.get_session(session_id, user_id)

        if session["status"] != "paused":
            raise ValueError("Only paused sessions can be resumed.")

        return self.repository.update_session_status(
            session_id,
            "running",
        )

    def stop_session(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:
        # Closing the positions and setting the status happen in one
        # transaction that holds the session row lock. The market-data worker
        # waits for this lock and then sees status 'stopped', so it cannot
        # reopen a position between the close and the status update.
        with self.repository.transaction() as conn:
            session = self.repository.get_session(
                session_id,
                user_id,
                conn=conn,
                for_update=True,
            )

            if session is None:
                raise ValueError("Trading session was not found.")

            if session["status"] == "stopped":
                return session

            timeframe = session["timeframe"]

            if session.get("instrument2_id") is not None:
                instrument1 = int(session["instrument_id"])
                instrument2 = int(session["instrument2_id"])

                open_legs = [
                    position
                    for position in self.repository.get_positions(session_id, conn=conn)
                    if float(position.get("quantity") or 0) != 0
                ]

                if open_legs:
                    market1 = self.repository.get_latest_market_candle(instrument1, timeframe)
                    market2 = self.repository.get_latest_market_candle(instrument2, timeframe)

                    if not market1 or not market2:
                        raise ValueError(
                            "Cannot stop this pairs-trading session because the "
                            "latest market price for both instruments is required."
                        )

                    close_timestamp = max(
                        self._utc(market1["timestamp"]),
                        self._utc(market2["timestamp"]),
                    )

                    # hedge_ratio only sizes new positions; an exit closes
                    # both legs completely, whatever the ratio.
                    self.execution_service.execute_pair_signal(
                        session,
                        signal="exit_manual",
                        instrument1=instrument1,
                        instrument2=instrument2,
                        price1=float(market1["close"]),
                        price2=float(market2["close"]),
                        hedge_ratio=1.0,
                        candle_timestamp=close_timestamp,
                        quote1=self._get_quote(instrument1),
                        quote2=self._get_quote(instrument2),
                        spread_rates=self._spread_rates(session, instrument1, instrument2),
                        conn=conn,
                    )
            else:
                # Single-asset session: close its open position at the latest persisted market close.
                for position in self.repository.get_positions(session_id, conn=conn):
                    if float(position.get("quantity") or 0) == 0:
                        continue

                    market = self.repository.get_latest_market_candle(
                        int(position["instrument_id"]),
                        timeframe,
                    )

                    if not market:
                        raise ValueError(
                            "Cannot stop this session because the latest market "
                            "price for an open position is unavailable."
                        )

                    self.execution_service.execute_signal(
                        session,
                        instrument_id=int(position["instrument_id"]),
                        signal="exit_manual",
                        reference_price=float(market["close"]),
                        candle_timestamp=self._utc(market["timestamp"]),
                        quote=self._get_quote(int(position["instrument_id"])),
                        spread_rates=self._spread_rates(session, position["instrument_id"]),
                        conn=conn,
                    )

            # Do not mark the session stopped if any position remains open.
            remaining_positions = [
                position
                for position in self.repository.get_positions(session_id, conn=conn)
                if float(position.get("quantity") or 0) != 0
            ]

            if remaining_positions:
                raise ValueError(
                    "Cannot stop the session because some positions could not "
                    "be closed. Open instrument IDs: "
                    + ", ".join(str(p["instrument_id"]) for p in remaining_positions)
                )

            return self.repository.update_session_status(
                session_id,
                "stopped",
                conn=conn,
            )

    def recover_sessions(self):
        # All session state (cash, positions, orders) lives in the database,
        # so running sessions continue automatically on the next candle.
        sessions = self.repository.list_running_sessions()

        logger.info(
            "Recovered %d running %s sessions",
            len(sessions),
            self.repository.SESSION_MODE,
        )

        return len(sessions)

    def _load_frame(
        self,
        instrument_id: int,
        timeframe: str,
        start: datetime,
        end_exclusive: datetime,
    ) -> pd.DataFrame:
        rows = self.market_data_repository.get_market_data_one_currency(
            crypto=instrument_id,
            timeframe=timeframe,
            start_date=start,
            end_date=end_exclusive,
        )

        return candles_to_frame(rows)

    def _calculate_signal(
        self,
        session: dict,
        candle_timestamp: datetime,
    ):
        # Run the strategy on the anchored window [warmup start, closed candle]
        # and return the position the strategy wants to hold after that candle.
        principle = StrategyPrinciple(session["principle"])

        params = StrategyFactory.validate_parameters(
            principle,
            session.get("parameters") or {},
        )

        timeframe = session["timeframe"]
        session_start = self._session_start(session)
        warmup_start = self._warmup_start(session, params)
        end_exclusive = candle_timestamp + TIMEFRAME_DELTAS[timeframe]
        target_timestamp = pd.Timestamp(candle_timestamp)

        hedge_ratio = None

        if principle != StrategyPrinciple.PAIRS_TRADING:
            frame = self._load_frame(
                int(session["instrument_id"]),
                timeframe,
                warmup_start,
                end_exclusive,
            )

            if frame.empty:
                return None

            # Do not calculate or execute a signal for a candle that is missing from the history.
            if not (frame["timestamp"] == target_timestamp).any():
                return None

            result, _, _ = run_strategy(principle, params, frame)

        else:
            data_a = self._load_frame(
                int(session["instrument_id"]),
                timeframe,
                warmup_start,
                end_exclusive,
            )
            data_b = self._load_frame(
                int(session["instrument2_id"]),
                timeframe,
                warmup_start,
                end_exclusive,
            )

            if data_a.empty or data_b.empty:
                return None

            frame = pair_frame(data_a, data_b)

            if len(frame) < 20:
                return None

            # Both instruments must have a candle for the exact target time.
            if not (frame["timestamp"] == target_timestamp).any():
                return None

            result, hedge_ratio, _intercept = run_strategy(principle, params, frame)

        if result is None or result.empty:
            return None

        state, source = self._implied_state(result, principle, session_start)

        if hedge_ratio is None and principle == StrategyPrinciple.PAIRS_TRADING:
            hedge_ratio = 1.0

        return {
            "signal": self._state_to_signal(state, source, principle),
            "target": state,
            "timestamp": self._utc(result.iloc[-1]["timestamp"]),
            "hedge_ratio": float(hedge_ratio) if hedge_ratio is not None else None,
        }

    async def on_candle_completed(
        self,
        previous_candle: dict,
        current_candle: dict,
    ):
        import asyncio

        await asyncio.to_thread(
            self._process_completed_candle,
            previous_candle,
            current_candle,
        )

    def _process_completed_candle(
        self,
        previous_candle: dict,
        current_candle: dict,
    ):
        try:
            timeframe = previous_candle["timeframe"]

            if timeframe not in TIMEFRAME_DELTAS:
                return

            delta = TIMEFRAME_DELTAS[timeframe]
            closed_ts = self._utc(previous_candle["timestamp"])
            current_ts = self._utc(current_candle["timestamp"])

            if current_ts != closed_ts + delta:
                # Do not trade across a missing interval.
                return

            # Only trade a candle while its successor is still forming. Kraken
            # sends a snapshot of historical candles after every (re)connect;
            # replaying those would fill orders at prices that are no longer
            # available. 5 seconds of tolerance for clock skew.
            now = datetime.now(timezone.utc)
            if now >= current_ts + delta + timedelta(seconds=5):
                logger.debug(
                    "Skipping stale %s candle %s (replayed from snapshot)",
                    timeframe,
                    closed_ts,
                )
                return

            instrument_id = int(previous_candle["instrument_id"])
            # Running sessions trade; paused sessions are only marked to market.
            sessions = self.repository.list_markable_sessions()

        except Exception:
            logger.exception("Trading session candle processing failed")
            return

        for session in sessions:
            # A failure in one session must not stop the others.
            try:
                self._process_session_candle(
                    session,
                    timeframe,
                    instrument_id,
                    closed_ts,
                    current_ts,
                    current_candle,
                )
            except Exception:
                logger.exception(
                    "Trading session candle processing failed for session %s",
                    session.get("id"),
                )

        if timeframe == "1m":
            self._mark_live_prices(sessions, instrument_id, current_candle)

    def _mark_live_prices(self, sessions: list[dict], instrument_id: int, current_candle: dict):
        # Sessions on a longer timeframe only trade when their own candle
        # closes. In between, their open positions are revalued every minute
        # at the latest price, so equity and unrealised PnL stay current.
        # last_processed_at is left alone: no candle of the session was processed.
        try:
            price = float(current_candle["open"])
        except (KeyError, TypeError, ValueError):
            return

        if price <= 0:
            return

        for session in sessions:
            if session.get("timeframe") == "1m":
                continue

            ids = {int(session["instrument_id"])}
            if session.get("instrument2_id") is not None:
                ids.add(int(session["instrument2_id"]))

            if instrument_id not in ids:
                continue

            try:
                self._mark_open_positions(
                    int(session["id"]),
                    {instrument_id: price},
                    None,
                    statuses=("running", "paused"),
                )
            except Exception:
                logger.exception(
                    "Live revaluation failed for trading session %s",
                    session.get("id"),
                )

    def _process_session_candle(
        self,
        session: dict,
        timeframe: str,
        instrument_id: int,
        closed_ts: datetime,
        current_ts: datetime,
        current_candle: dict,
    ):
        if session["timeframe"] != timeframe:
            return

        is_pair = session.get("instrument2_id") is not None

        ids = {int(session["instrument_id"])}
        if is_pair:
            ids.add(int(session["instrument2_id"]))

        if instrument_id not in ids:
            return

        # Never trade candles that closed before the session started.
        if closed_ts + TIMEFRAME_DELTAS[timeframe] <= self._session_start(session):
            return

        if is_pair:
            # Both legs must have started the next interval before processing a pair candle.
            next_a = self.repository.get_market_candle(
                int(session["instrument_id"]), timeframe, current_ts
            )
            next_b = self.repository.get_market_candle(
                int(session["instrument2_id"]), timeframe, current_ts
            )

            if not next_a or not next_b:
                return
        else:
            next_a = current_candle
            next_b = None

        if session.get("status") == "paused":
            prices = {int(session["instrument_id"]): float(next_a["open"])}
            if is_pair:
                prices[int(session["instrument2_id"])] = float(next_b["open"])
            self._mark_paused_session(int(session["id"]), prices, current_ts)
            return

        if session.get("status") != "running":
            return

        signal_data = self._calculate_signal(session, closed_ts)

        if not signal_data:
            return

        session_id = int(session["id"])
        signal = signal_data["signal"]

        # The claim (unique per session and candle) and the resulting orders
        # commit together: if execution fails, the claim is rolled back and
        # the candle is not silently marked as processed.
        with self.repository.transaction() as conn:
            signal_id = self.repository.claim_candle(
                session_id,
                timeframe,
                closed_ts,
                conn=conn,
            )

            if signal_id is None:
                return

            if is_pair:
                prices = {
                    int(session["instrument_id"]): float(next_a["open"]),
                    int(session["instrument2_id"]): float(next_b["open"]),
                }

                self.execution_service.execute_pair_signal(
                    session,
                    signal=signal,
                    instrument1=int(session["instrument_id"]),
                    instrument2=int(session["instrument2_id"]),
                    price1=prices[int(session["instrument_id"])],
                    price2=prices[int(session["instrument2_id"])],
                    hedge_ratio=float(signal_data.get("hedge_ratio") or 1.0),
                    candle_timestamp=current_ts,
                    quote1=self._get_quote(int(session["instrument_id"])),
                    quote2=self._get_quote(int(session["instrument2_id"])),
                    spread_rates=self._spread_rates(
                        session, session["instrument_id"], session["instrument2_id"]
                    ),
                    signal_id=signal_id,
                    conn=conn,
                    require_running=True,
                )
            else:
                prices = {instrument_id: float(next_a["open"])}

                self.execution_service.execute_signal(
                    session,
                    instrument_id=instrument_id,
                    signal=signal,
                    reference_price=prices[instrument_id],
                    candle_timestamp=current_ts,
                    quote=self._get_quote(instrument_id),
                    spread_rates=self._spread_rates(session, instrument_id),
                    signal_id=signal_id,
                    conn=conn,
                    require_running=True,
                )

            refreshed = self.repository.get_session(session_id, conn=conn)

            if refreshed is None or refreshed.get("status") != "running":
                return

            self.portfolio_service.mark_to_market(
                refreshed,
                prices,
                current_ts,
                conn=conn,
            )

    def _mark_paused_session(
        self,
        session_id: int,
        prices: dict[int, float],
        timestamp: datetime,
    ):
        # A paused session places no orders, but its open positions keep their
        # market value: revalue them at the new candle's open price.
        self._mark_open_positions(session_id, prices, timestamp, statuses=("paused",))

    def _mark_open_positions(
        self,
        session_id: int,
        prices: dict[int, float],
        timestamp: datetime | None,
        *,
        statuses: tuple[str, ...],
    ):
        # The row lock makes sure a concurrent order, resume or stop is not overwritten.
        with self.repository.transaction() as conn:
            locked = self.repository.get_session(session_id, conn=conn, for_update=True)

            if locked is None or locked.get("status") not in statuses:
                return

            open_instruments = {
                int(position["instrument_id"])
                for position in self.repository.get_positions(session_id, conn=conn)
                if float(position.get("quantity") or 0) != 0
            }

            if not open_instruments.intersection(int(i) for i in prices):
                return

            self.portfolio_service.mark_to_market(
                locked,
                prices,
                timestamp,
                conn=conn,
            )


paper_trading_service = TradingSessionService()
