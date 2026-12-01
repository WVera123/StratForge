
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import pandas as pd

from modules.market_data.repositories.market_data_repo import MarketDataRepository
from modules.strategy.repositories.strategy_repo import StrategyRepository
from modules.strategy.schemas.strategy import StrategyPrinciple
from strategies.strategy_factory import StrategyFactory

from modules.paper_trading.repositories.paper_trading_repo import PaperTradingRepository
from modules.paper_trading.services.paper_execution_service import PaperExecutionService
from modules.paper_trading.services.paper_portfolio_service import PaperPortfolioService


logger = logging.getLogger(__name__)

TIMEFRAME_DELTAS = {
    "1m": timedelta(minutes=1),
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
}


class PaperTradingService:
    def __init__(
        self,
        repository=None,
        strategy_repository=None,
        market_data_repository=None,
        execution_service=None,
        portfolio_service=None,
    ):
        self.repository = repository or PaperTradingRepository()
        self.strategy_repository = strategy_repository or StrategyRepository()
        self.market_data_repository = market_data_repository or MarketDataRepository()
        self.portfolio_service = portfolio_service or PaperPortfolioService(self.repository)
        self.execution_service = execution_service or PaperExecutionService(
            self.repository,
            self.portfolio_service,
        )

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

    @staticmethod
    def _normalize_settings(raw: dict) -> dict:
        raw = raw or {}

        initial_capital = raw.get(
            "initial_capital",
            raw.get("initialCapital", 10000),
        )
        position_allocation = raw.get(
            "position_allocation",
            raw.get("positionAllocation", 1.0),
        )

        return {
            "initialCapital": float(
                10000 if initial_capital is None else initial_capital
            ),
            "takerFee": float(
                raw.get("taker_fee", raw.get("takerFee", 0)) or 0
            ),
            "makerFee": float(
                raw.get("maker_fee", raw.get("makerFee", 0)) or 0
            ),
            "slippage": float(raw.get("slippage", 0) or 0),
            "positionSizing": str(
                raw.get("position_sizing", raw.get("positionSizing", "fixed"))
                or "fixed"
            ),
            "positionAllocation": float(
                1.0 if position_allocation is None else position_allocation / 100
            ),
        }
        
    def get_session_chart_data(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:

        session = self.get_session(session_id, user_id)

        created_at = session.get("created_at")

        if not created_at:
            raise ValueError(
                "This paper-trading session has no creation timestamp."
            )

        created_at = self._utc(created_at)
        timeframe = session["timeframe"]

        if timeframe not in TIMEFRAME_DELTAS:
            raise ValueError(
                "Unsupported timeframe. Use 1m, 1h or 1d."
            )

        principle = StrategyPrinciple(session["principle"])

        # Validate the parameters stored with the session.
        parameters = StrategyFactory.validate_parameters(
            principle,
            session.get("parameters") or {},
        )

        strategy = StrategyFactory.get_strategy(principle)

        # Indicators need historical candles to calculate their initial values.
        # These candles are used for calculations but will not be displayed.
        lookback = int(
            StrategyFactory.get_max_lookback(parameters) or 0
        )

        warmup_candles = max(50, lookback * 3)
        warmup_start = (
            created_at
            - TIMEFRAME_DELTAS[timeframe] * warmup_candles
        )

        end_date = datetime.now(timezone.utc)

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

            if not rows:
                return pd.DataFrame()

            frame = pd.DataFrame(rows)

            frame["timestamp"] = pd.to_datetime(
                frame["timestamp"],
                utc=True,
            )

            for column in (
                "open",
                "high",
                "low",
                "close",
                "volume",
            ):
                if column in frame.columns:
                    frame[column] = pd.to_numeric(
                        frame[column],
                        errors="coerce",
                    )

            required_columns = [
                "timestamp",
                "open",
                "high",
                "low",
                "close",
                "volume",
            ]

            frame = frame.dropna(
                subset=required_columns
            )

            return (
                frame.sort_values("timestamp")
                .drop_duplicates(
                    subset=["timestamp"],
                    keep="last",
                )
                .reset_index(drop=True)
            )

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

            result = strategy.run(frame, parameters)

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

            pair_frame = pd.merge(
                data_a[["timestamp", "close"]],
                data_b[["timestamp", "close"]],
                on="timestamp",
                how="inner",
                suffixes=("_a", "_b"),
            )

            pair_frame = (
                pair_frame.sort_values("timestamp")
                .dropna()
                .reset_index(drop=True)
            )

            if pair_frame.empty:
                return {
                    "session_id": session_id,
                    "created_at": created_at.isoformat(),
                    "principle": principle.value,
                    "timeframe": timeframe,
                    "data": [],
                }

            strategy_result = strategy.run(
                pair_frame,
                parameters,
            )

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

                if hedge_ratio is not None:
                    chart_data["hedge_ratio"] = float(
                        hedge_ratio
                    )

                if intercept is not None:
                    chart_data["intercept"] = float(
                        intercept
                    )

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
                "You do not have permission to paper trade this strategy."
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

        if strategy_data["timeframe"] not in TIMEFRAME_DELTAS:
            raise ValueError("Unsupported timeframe. Use 1m, 1h or 1d.")

        # Validate parameters at session creation, not on the first live candle.
        StrategyFactory.validate_parameters(
            principle_enum,
            strategy_data.get("parameters") or {},
        )

        raw_settings = self.strategy_repository.get_settings(user_id=user_id)
        settings = self._normalize_settings(raw_settings)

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

        return self.repository.create_session(
            user_id=user_id,
            strategy=strategy_data,
            settings=settings,
        )

    def get_session(
        self,
        session_id: int,
        user_id: int | None = None,
    ) -> dict:
        session = self.repository.get_session(session_id, user_id)

        if session is None:
            raise ValueError("Paper-trading session was not found.")

        return session

    def list_sessions(
        self,
        user_id: int,
        status: str | None = None,
    ) -> list[dict]:
        return self.repository.list_sessions(user_id, status)

    def get_session_details(
        self,
        session_id: int,
        user_id: int,
    ) -> dict:
        session = self.get_session(session_id, user_id)

        return {
            "session": session,
            "positions": self.repository.get_positions(session_id),
            "orders": self.repository.list_orders(session_id),
            "trades": self.repository.list_trades(session_id),
            "activity": self.repository.get_session_activity(session_id),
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
        session = self.get_session(session_id, user_id)

        if session["status"] == "stopped":
            return session

        is_pair = session.get("instrument2_id") is not None

        if is_pair:
            instrument1 = int(session["instrument_id"])
            instrument2 = int(session["instrument2_id"])
            timeframe = session["timeframe"]

            market1 = self.repository.get_latest_market_candle(
                instrument1,
                timeframe,
            )
            market2 = self.repository.get_latest_market_candle(
                instrument2,
                timeframe,
            )

            if not market1 or not market2:
                raise ValueError(
                    "Cannot stop this pairs-trading session because the "
                    "latest market price for both instruments is required."
                )

            timestamp1 = self._utc(market1["timestamp"])
            timestamp2 = self._utc(market2["timestamp"])

            close_timestamp = max(timestamp1, timestamp2)

            self.execution_service.execute_pair_signal(
                session,
                signal="exit_manual",
                instrument1=instrument1,
                instrument2=instrument2,
                price1=float(market1["close"]),
                price2=float(market2["close"]),
                hedge_ratio=1.0,
                candle_timestamp=close_timestamp,
            )

        else:
            # Single-asset session: close its open position at the latest persisted market close.
            for position in self.repository.get_positions(session_id):
                quantity = float(position.get("quantity") or 0)

                if quantity == 0:
                    continue

                market = self.repository.get_latest_market_candle(
                    int(position["instrument_id"]),
                    session["timeframe"],
                )

                if not market:
                    raise ValueError(
                        "Cannot stop this session because the latest market "
                        "price for an open position is unavailable."
                    )

                timestamp = self._utc(market["timestamp"])

                self.execution_service.execute_signal(
                    session,
                    instrument_id=int(position["instrument_id"]),
                    signal="exit_manual",
                    reference_price=float(market["close"]),
                    candle_timestamp=timestamp,
                )

                session = self.get_session(session_id, user_id)

        # Do not mark the session stopped if any position remains open.
        remaining_positions = [
            position
            for position in self.repository.get_positions(session_id)
            if float(position.get("quantity") or 0) != 0
        ]

        if remaining_positions:
            remaining_instruments = [
                str(position["instrument_id"])
                for position in remaining_positions
            ]

            raise ValueError(
                "Cannot stop the session because some positions could not "
                "be closed. Open instrument IDs: "
                + ", ".join(remaining_instruments)
            )

        return self.repository.update_session_status(
            session_id,
            "stopped",
        )

    def recover_sessions(self):
        """
        Running sessions are already persisted; historical candles are not
        replayed automatically after a restart.
        """
        sessions = self.repository.list_running_sessions()

        logger.info(
            "Recovered %d running paper-trading sessions",
            len(sessions),
        )

        return len(sessions)

    def _load_single_asset_frame(
        self,
        instrument_id: int,
        timeframe: str,
        end_exclusive: datetime,
        limit: int = 2000,
    ) -> pd.DataFrame:
        # A bounded rolling window avoids recalculating indicators over the entire candle history.
        rows = self.market_data_repository.get_recent_market_data_one_currency(
            crypto=instrument_id,
            timeframe=timeframe,
            limit=limit,
        )

        if not rows:
            return pd.DataFrame()

        frame = pd.DataFrame(rows)

        frame["timestamp"] = pd.to_datetime(
            frame["timestamp"],
            utc=True,
        )

        for col in ("open", "high", "low", "close", "volume"):
            frame[col] = pd.to_numeric(
                frame[col],
                errors="coerce",
            )

        frame = frame.dropna(
            subset=[
                "timestamp",
                "open",
                "high",
                "low",
                "close",
                "volume",
            ]
        )

        # Exclude candles at or after the next interval boundary.
        frame = frame[
            frame["timestamp"] < pd.Timestamp(end_exclusive)
        ]

        return (
            frame.sort_values("timestamp")
            .reset_index(drop=True)
        )

    def _calculate_signal(
        self,
        session: dict,
        candle_timestamp: datetime,
    ):
        principle = StrategyPrinciple(session["principle"])

        params = StrategyFactory.validate_parameters(
            principle,
            session.get("parameters") or {},
        )

        strategy = StrategyFactory.get_strategy(principle)

        lookback = int(
            StrategyFactory.get_max_lookback(params) or 0
        )

        history_limit = min(
            10000,
            max(2000, lookback * 3),
        )

        timeframe = session["timeframe"]
        end_exclusive = (
            candle_timestamp + TIMEFRAME_DELTAS[timeframe]
        )

        target_timestamp = pd.Timestamp(candle_timestamp)

        if principle != StrategyPrinciple.PAIRS_TRADING:
            frame = self._load_single_asset_frame(
                int(session["instrument_id"]),
                timeframe,
                end_exclusive,
                history_limit,
            )

            if frame.empty:
                return None

            frame = frame[
                frame["timestamp"] <= target_timestamp
            ].reset_index(drop=True)

            if frame.empty:
                return None

            # Do not calculate or execute a signal for a candle that is missing from the single-asset history.
            if not (frame["timestamp"] == target_timestamp).any():
                return None

            result = strategy.run(frame, params)

            if result is None or result.empty:
                return None

            last = result.iloc[-1]

            return {
                "signal": str(last.get("signal", "hold")),
                "timestamp": self._utc(last["timestamp"]),
            }

        # Pairs-trading strategy: load and align both instruments.
        instrument1 = int(session["instrument_id"])
        instrument2 = int(session["instrument2_id"])

        data_a = self._load_single_asset_frame(
            instrument1,
            timeframe,
            end_exclusive,
            history_limit,
        )

        data_b = self._load_single_asset_frame(
            instrument2,
            timeframe,
            end_exclusive,
            history_limit,
        )

        if data_a.empty or data_b.empty:
            return None

        frame = pd.merge(
            data_a[["timestamp", "close"]],
            data_b[["timestamp", "close"]],
            on="timestamp",
            how="inner",
            suffixes=("_a", "_b"),
        ).dropna()

        frame = (
            frame.sort_values("timestamp")
            .reset_index(drop=True)
        )

        frame = frame[
            frame["timestamp"] <= target_timestamp
        ].reset_index(drop=True)

        if len(frame) < 20:
            return None

        # Both instruments must have a candle for the exact target time.
        if not (frame["timestamp"] == target_timestamp).any():
            return None

        result = strategy.run(frame, params)

        if isinstance(result, tuple):
            result, hedge_ratio, _intercept = result
        else:
            hedge_ratio = float(
                getattr(params, "hedge_ratio", 1.0)
            )

        if result is None or result.empty:
            return None

        last = result.iloc[-1]

        return {
            "signal": str(last.get("signal", "hold")),
            "timestamp": self._utc(last["timestamp"]),
            "hedge_ratio": float(hedge_ratio),
        }

    async def on_candle_completed(
        self,
        previous_candle: dict,
        current_candle: dict,
    ):
        """Run strategy calculation and SQL operations off the WebSocket event loop."""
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
        """Called after a new interval begins; previous_candle is now closed."""
        try:
            timeframe = previous_candle["timeframe"]

            closed_ts = self._utc(previous_candle["timestamp"])
            current_ts = self._utc(current_candle["timestamp"])

            if (
                timeframe not in TIMEFRAME_DELTAS
                or current_ts != closed_ts + TIMEFRAME_DELTAS[timeframe]
            ):
                # Do not trade stale candles after a disconnect or missing interval.
                return

            instrument_id = int(previous_candle["instrument_id"])
            sessions = self.repository.list_running_sessions()

            for session in sessions:
                if session["timeframe"] != timeframe:
                    continue

                ids = {int(session["instrument_id"])}

                if session.get("instrument2_id") is not None:
                    ids.add(int(session["instrument2_id"]))

                if instrument_id not in ids:
                    continue

                if session.get("instrument2_id") is not None:
                    # Both legs must have started the next interval before processing a pair candle.
                    next_a = self.repository.get_market_candle(
                        int(session["instrument_id"]),
                        timeframe,
                        current_ts,
                    )

                    next_b = self.repository.get_market_candle(
                        int(session["instrument2_id"]),
                        timeframe,
                        current_ts,
                    )

                    if not next_a or not next_b:
                        continue

                    if not self.repository.get_market_candle(
                        int(session["instrument_id"]),
                        timeframe,
                        closed_ts,
                    ):
                        continue

                    if not self.repository.get_market_candle(
                        int(session["instrument2_id"]),
                        timeframe,
                        closed_ts,
                    ):
                        continue

                else:
                    if int(session["instrument_id"]) != instrument_id:
                        continue

                    next_a = current_candle

                signal_data = self._calculate_signal(
                    session,
                    closed_ts,
                )

                if not signal_data:
                    continue

                # Unique DB key is the final guard against duplicate WebSocket deliveries.
                if not self.repository.claim_candle(
                    int(session["id"]),
                    timeframe,
                    closed_ts,
                ):
                    continue

                signal = signal_data["signal"]

                if session.get("instrument2_id") is not None:
                    self.execution_service.execute_pair_signal(
                        session,
                        signal=signal,
                        instrument1=int(session["instrument_id"]),
                        instrument2=int(session["instrument2_id"]),
                        price1=float(next_a["open"]),
                        price2=float(next_b["open"]),
                        hedge_ratio=float(signal_data["hedge_ratio"]),
                        candle_timestamp=current_ts,
                    )

                    prices = {
                        int(session["instrument_id"]): float(next_a["open"]),
                        int(session["instrument2_id"]): float(next_b["open"]),
                    }

                else:
                    self.execution_service.execute_signal(
                        session,
                        instrument_id=instrument_id,
                        signal=signal,
                        reference_price=float(next_a["open"]),
                        candle_timestamp=current_ts,
                    )

                    prices = {
                        instrument_id: float(next_a["open"]),
                    }

                refreshed = self.get_session(int(session["id"]))

                self.portfolio_service.mark_to_market(
                    refreshed,
                    prices,
                    current_ts,
                )

        except Exception:
            logger.exception(
                "Paper-trading candle processing failed"
            )


paper_trading_service = PaperTradingService()