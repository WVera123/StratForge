from datetime import date, datetime, timedelta
import pandas as pd
import numpy as np

from modules.strategy.repositories.strategy_repo import StrategyRepository

from modules.strategy.schemas.strategy import StrategyPrinciple
from modules.execution.signals import TIMEFRAME_DELTAS

from strategies.strategy_factory import StrategyFactory


class StrategyInUseError(Exception):
    # The strategy is still linked to paper or live trading sessions.
    pass


def _describe_sessions(usage):
    parts = [
        f"{row['count']} {row['mode']} ({row['status']})"
        for row in usage
    ]
    total = sum(int(row["count"]) for row in usage)
    noun = "session" if total == 1 else "sessions"
    return f"{total} trading {noun}: {', '.join(parts)}"


class StrategyService:

    STARTING_CAPITAL = 10_000.0

    def __init__(self):
        self.repository = StrategyRepository()

    def get_strategies(self, user_id: int | None = None):
        strategies = self.repository.get_strategies(user_id)
        result = []
        for strategy in strategies:
            try:
                validated = StrategyFactory.validate_parameters(strategy.principle, strategy.parameters)
                strategy.parameters = self._get_enabled_parameters(strategy.principle, validated)
            except Exception:
                pass
            result.append(strategy.to_dict())
        return result

    def get_owned_strategy(self, strategy_id: int, user_id: int):
        # Another user's strategy is reported as missing, so its id reveals nothing.
        strategy = self.repository.get_strategy_by_id(strategy_id)

        if int(strategy.user_id) != int(user_id):
            raise ValueError(f"Strategy with id {strategy_id} was not found.")

        return strategy

    def get_strategy(self, strategy_id: int, user_id: int):
        strategy = self.get_owned_strategy(strategy_id, user_id)
        try:
            validated = StrategyFactory.validate_parameters(strategy.principle, strategy.parameters)
            strategy.parameters = self._get_enabled_parameters(strategy.principle, validated)
        except Exception:
            pass
        return strategy.to_dict()

    def get_feature_groups(self, principle: str):
        try:
            principle_enum = StrategyPrinciple(principle)
        except ValueError:
            raise ValueError(f"Unknown strategy principle: {principle}")

        schema = StrategyFactory.get_parameter_schema(principle_enum)
        return getattr(schema, "FEATURE_GROUPS", {})

    def get_parameters(self, principle: str):
        try:
            principle_enum = StrategyPrinciple(principle)
        except ValueError:
            raise ValueError(f"Unknown strategy principle: {principle}")

        schema = StrategyFactory.get_parameter_schema(principle_enum)
        feature_groups = getattr(schema, "FEATURE_GROUPS", {})

        param_to_feature = {}

        for f_key, f_data in feature_groups.items():
            if isinstance(f_data, list):
                label = f_key.replace("use_", "").replace("_", " ").title()
                params_list = f_data
            else:
                label = f_data.get("label", f_key.replace("use_", "").replace("_", " ").title())
                params_list = f_data.get("parameters", [])

            param_to_feature[f_key] = {
                "feature_key": f_key,
                "feature_label": label,
                "is_feature_toggle": True
            }

            for p_name in params_list:
                param_to_feature[p_name] = {
                    "feature_key": f_key,
                    "feature_label": label,
                    "is_feature_toggle": False
                }

        result = []
        for name, field in schema.model_fields.items():
            annotation = field.annotation

            if annotation is bool:
                field_type = "boolean"
            elif annotation is int:
                field_type = "integer"
            elif annotation is float:
                field_type = "number"
            else:
                field_type = "string"

            minimum = None
            maximum = None
            for item in field.metadata:
                if hasattr(item, "ge") and item.ge is not None:
                    minimum = item.ge
                if hasattr(item, "gt") and item.gt is not None:
                    minimum = item.gt
                if hasattr(item, "le") and item.le is not None:
                    maximum = item.le
                if hasattr(item, "lt") and item.lt is not None:
                    maximum = item.lt
                    
            meta = param_to_feature.get(name)
            result.append({
                "name": name,
                "label": name.replace("_", " ").title(),
                "type": field_type,
                "default": field.default,
                "description": field.description,
                "min": minimum,
                "max": maximum,
                "feature_key": meta["feature_key"] if meta else None,
                "feature_label": meta["feature_label"] if meta else None,
                "is_feature_toggle": meta["is_feature_toggle"] if meta else False
            })

        return result

    def _filter_trades(self, trades, start_date, end_date):
        if not trades:
            return []

        result = []
        start_timestamp = pd.Timestamp(start_date, tz="UTC") if start_date is not None else None
        
        if end_date is not None:
            if isinstance(end_date, str) and len(end_date) == 10:
                end_timestamp = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
            elif isinstance(end_date, date) and not isinstance(end_date, datetime):
                end_timestamp = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
            else:
                end_timestamp = pd.Timestamp(end_date, tz="UTC")
        else:
            end_timestamp = None

        for item in trades:
            timestamp = pd.Timestamp(item["timestamp"])
            if start_timestamp is not None and timestamp < start_timestamp:
                continue
            if end_timestamp is not None and timestamp >= end_timestamp:
                continue
            result.append(item)

        return result

    def get_max_lookback(self, parameters):
        return StrategyFactory.get_max_lookback(parameters)

    def _get_enabled_parameters(self, principle, parameters):
        return StrategyFactory.get_enabled_parameters(principle, parameters)

    def create_strategy(self, strategy, user_id: int):
        validated_parameters = StrategyFactory.validate_parameters(strategy.principle, strategy.parameters)
        strategy.parameters = self._get_enabled_parameters(strategy.principle, validated_parameters)

        created = self.repository.create_strategy(
            user_id=user_id,
            title=strategy.title,
            crypto1=strategy.crypto1,
            crypto2=strategy.crypto2,
            timeframe=strategy.timeframe,
            principle=strategy.principle.value,
            start_date=strategy.start_date,
            split=strategy.split,
            parameters=strategy.parameters,
            position_sizing=strategy.position_sizing,
            position_allocation=strategy.position_allocation,
        )
        return created.to_dict() if hasattr(created, "to_dict") else created
        
    def get_delete_blocker(self, strategy_id: int, user_id: int):
        # Why the strategy cannot be deleted, or None when it can. Sessions
        # keep their orders and trades linked to the strategy, so a strategy
        # with sessions is not deleted.
        self.get_owned_strategy(strategy_id, user_id)

        usage = self.repository.get_session_usage(strategy_id)
        active = [row for row in usage if row["status"] != "stopped"]

        if active:
            return (
                f"This strategy is used by {_describe_sessions(active)}. "
                "Stop these sessions before deleting the strategy."
            )

        if usage:
            return (
                f"This strategy has trading history in {_describe_sessions(usage)}. "
                "A strategy with paper or live trading history cannot be deleted."
            )

        return None

    def delete_strategy(self, strategy_id: int, user_id: int):
        blocker = self.get_delete_blocker(strategy_id, user_id)

        if blocker:
            raise StrategyInUseError(blocker)

        return self.repository.delete_strategy(strategy_id)
    
    def edit_strategy(self, strategy_id: int, strategy, user_id: int):
        self.get_owned_strategy(strategy_id, user_id)
        validated_parameters = StrategyFactory.validate_parameters(strategy.principle, strategy.parameters)
        strategy.parameters = self._get_enabled_parameters(strategy.principle, validated_parameters)

        edited = self.repository.edit_strategy(
            strategy_id=strategy_id,
            user_id=user_id,
            title=strategy.title,
            crypto1=strategy.crypto1,
            crypto2=strategy.crypto2,
            timeframe=strategy.timeframe,
            principle=strategy.principle.value,
            start_date=strategy.start_date,
            split=strategy.split,
            parameters=strategy.parameters,
            position_sizing=strategy.position_sizing,
            position_allocation=strategy.position_allocation,
        )

        return edited.to_dict() if hasattr(edited, "to_dict") else edited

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

        warmup_candles = max(lookback * 2, 50)

        delta = TIMEFRAME_DELTAS.get(timeframe)
        return start_date - delta * warmup_candles if delta else start_date

    def _filter_requested_range(self, df, start_date, end_date):
        if df.empty:
            return df

        result = df.copy()
        result["timestamp"] = pd.to_datetime(result["timestamp"], utc=True)

        if start_date is not None:
            start_timestamp = pd.Timestamp(start_date, tz="UTC")
            result = result[result["timestamp"] >= start_timestamp]

        if end_date is not None:
            if isinstance(end_date, str) and len(end_date) == 10:
                end_timestamp = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
            elif isinstance(end_date, date) and not isinstance(end_date, datetime):
                end_timestamp = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
            else:
                end_timestamp = pd.Timestamp(end_date, tz="UTC")

            result = result[result["timestamp"] < end_timestamp]

        return result.reset_index(drop=True)