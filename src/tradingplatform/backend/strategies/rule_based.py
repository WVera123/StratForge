import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy


class RuleBasedStrategy(BaseStrategy):

    VARIABLE_ALIASES = {
        "price": "price",
    }

    OPERATOR_ALIASES = {
        "moves up": "moves_up",
        "moves_up": "moves_up",
        "above": "above",
        "moves down": "moves_down",
        "moves_down": "moves_down",
        "below": "below",
        "drops from high": "drops_from_high",
        "drops_from_high": "drops_from_high",
        "rises from low": "rises_from_low",
        "rises_from_low": "rises_from_low",
    }

    WINDOW_OPERATORS = {"drops_from_high", "rises_from_low"}

    DEFAULT_LOOKBACK = 20

    ACTIONS = {"buy", "sell"}

    @classmethod
    def max_lookback(cls, tokens):
        # Largest "over the last N candles" window in the rules, for the warmup.
        lookbacks = [
            condition["lookback"]
            for rule in cls()._parse_rules(tokens or [])
            for condition in rule["conditions"]
            if condition.get("lookback")
        ]

        return max(lookbacks) if lookbacks else 1

    def run(
        self,
        df: pd.DataFrame,
        parameters
    ) -> pd.DataFrame:

        result = df.copy()

        signals = np.full(
            len(result),
            "hold",
            dtype=object
        )

        order_percentages = np.zeros(
            len(result),
            dtype=float
        )

        rule_indexes = np.full(
            len(result),
            -1,
            dtype=int
        )

        tokens = getattr(
            parameters,
            "tokens",
            []
        ) or []

        rules = self._parse_rules(tokens)

        if not rules:
            result["signal"] = signals
            result["order_percentage"] = order_percentages
            result["rule_index"] = rule_indexes

            return result

        closes = pd.to_numeric(
            result["close"],
            errors="coerce"
        ).to_numpy(dtype=float)

        # Highest and lowest close over each window size the rules use,
        # including the current candle; NaN until the window is full.
        close_series = pd.Series(closes)
        rolling_highs = {}
        rolling_lows = {}

        lookbacks = {
            condition["lookback"]
            for rule in rules
            for condition in rule["conditions"]
            if condition.get("lookback")
        }

        for lookback in lookbacks:

            window = close_series.rolling(
                window=lookback,
                min_periods=lookback
            )

            rolling_highs[lookback] = window.max().to_numpy(dtype=float)
            rolling_lows[lookback] = window.min().to_numpy(dtype=float)

        for i in range(1, len(result)):

            current_price = closes[i]
            previous_price = closes[i - 1]

            if not np.isfinite(current_price):
                continue

            if not np.isfinite(previous_price):
                continue

            if previous_price <= 0:
                continue

            for rule_index, rule in enumerate(rules):

                # The rule fires when every condition of at least one
                # AND-group matches (groups are joined by OR).
                if not any(
                    all(
                        self._condition_matches(
                            rule=condition,
                            current_price=current_price,
                            previous_price=previous_price,
                            recent_high=(
                                rolling_highs[condition["lookback"]][i]
                                if condition.get("lookback")
                                else None
                            ),
                            recent_low=(
                                rolling_lows[condition["lookback"]][i]
                                if condition.get("lookback")
                                else None
                            )
                        )
                        for condition in group
                    )
                    for group in rule["groups"]
                ):
                    continue

                signals[i] = rule["action"]
                order_percentages[i] = rule["percentage"]
                rule_indexes[i] = rule_index

                # First matching rule wins.
                break

        result["signal"] = signals
        result["order_percentage"] = order_percentages
        result["rule_index"] = rule_indexes

        return result

    def _parse_rules(self, tokens):

        normalized_tokens = []

        for token in tokens:

            if not isinstance(token, dict):
                continue

            normalized_tokens.append({
                "label": str(
                    token.get("label", "")
                ).strip().lower(),

                "value": str(
                    token.get("value", "")
                ).strip().lower(),

                "type": str(
                    token.get("type", "")
                ).strip().lower(),

                "paramValue": token.get("paramValue"),

                "paramLookback": token.get("paramLookback"),
            })

        if not normalized_tokens:
            return []

        clauses = []
        current_clause = []

        for token in normalized_tokens:

            label = token["label"]
            value = token["value"]

            is_if = (
                label == "if"
                or value == "if"
            )

            if is_if:

                if current_clause:
                    clauses.append(current_clause)

                current_clause = [token]

            else:

                current_clause.append(token)

        if current_clause:
            clauses.append(current_clause)

        rules = []

        for clause in clauses:

            rule = self._parse_single_rule(clause)

            if rule is not None:
                rules.append(rule)

        return rules

    def _parse_single_rule(self, tokens):

        # A rule is IF <condition> [AND|OR <condition> ...] THEN <action>.
        # AND binds tighter than OR, so "A AND B OR C" is "(A and B) or C":
        # groups holds the AND-groups, joined by OR. Two conditions without
        # a keyword between them are joined by OR.
        groups = []
        connector = None
        variable = None
        action = None
        action_percentage = None

        for token in tokens:

            label = token["label"]
            value = token["value"]
            token_type = token["type"]

            if (value or label) in {"and", "or"}:

                connector = value or label

            elif token_type == "variable":

                variable_value = (value or label).strip().lower()

                if variable_value in self.VARIABLE_ALIASES:
                    variable = self.VARIABLE_ALIASES[variable_value]

            elif token_type == "operator":

                operator = (
                    self.OPERATOR_ALIASES.get(value)
                    or self.OPERATOR_ALIASES.get(label)
                )

                # "OR moves down 5" without repeating "price" reuses the
                # variable of the previous condition.
                if operator and variable is not None:

                    condition = self._build_condition(
                        variable=variable,
                        operator=operator,
                        raw_value=token.get("paramValue"),
                        raw_lookback=token.get("paramLookback")
                    )

                    if condition is not None:

                        if connector == "and" and groups:
                            groups[-1].append(condition)
                        else:
                            groups.append([condition])

                    connector = None

            elif token_type == "action":

                action_value = (value or label).strip().lower()

                if action_value in self.ACTIONS:
                    action = action_value
                    action_percentage = self._to_float(
                        token.get("paramValue")
                    )

            if action is None and label in self.ACTIONS:
                action = label
                action_percentage = self._to_float(
                    token.get("paramValue")
                )

        if not groups:
            return None

        if action is None:
            return None

        if action_percentage is None:
            action_percentage = 100.0

        action_percentage = max(
            0.0,
            min(
                100.0,
                float(action_percentage)
            )
        )

        return {
            "groups": groups,
            "conditions": [
                condition
                for group in groups
                for condition in group
            ],
            "action": action,
            "percentage": action_percentage,
        }

    @staticmethod
    def _to_float(raw_value):

        if raw_value in (None, ""):
            return None

        try:
            return float(raw_value)
        except (TypeError, ValueError):
            return None

    def _build_condition(
        self,
        variable,
        operator,
        raw_value,
        raw_lookback
    ):

        threshold = self._to_float(raw_value)
        lookback = None

        if operator in self.WINDOW_OPERATORS:

            parsed_lookback = self._to_float(raw_lookback)

            lookback = (
                int(parsed_lookback)
                if parsed_lookback is not None
                else self.DEFAULT_LOOKBACK
            )

            lookback = max(2, lookback)

        if operator in {
            "moves_up",
            "moves_down",
            "drops_from_high",
            "rises_from_low"
        }:

            threshold = max(
                0.0,
                threshold if threshold is not None else 0.0
            )

        elif operator in {
            "above",
            "below"
        }:

            if threshold is None:
                return None

        return {
            "variable": variable,
            "operator": operator,
            "threshold": threshold,
            "lookback": lookback,
        }

    def _condition_matches(
        self,
        rule,
        current_price,
        previous_price,
        recent_high=None,
        recent_low=None
    ):

        variable = rule["variable"]
        operator = rule["operator"]
        threshold = rule["threshold"]

        if variable != "price":
            return False

        value = current_price

        if operator == "moves_up":

            price_change_pct = (
                (
                    current_price
                    - previous_price
                )
                / previous_price
            ) * 100.0

            return (
                price_change_pct
                >= threshold
            )

        if operator == "moves_down":

            price_change_pct = (
                (
                    current_price
                    - previous_price
                )
                / previous_price
            ) * 100.0

            return (
                price_change_pct
                <= -threshold
            )

        if operator == "drops_from_high":

            if (
                recent_high is None
                or not np.isfinite(recent_high)
                or recent_high <= 0
            ):
                return False

            drop_pct = (
                (recent_high - current_price)
                / recent_high
            ) * 100.0

            return drop_pct >= threshold

        if operator == "rises_from_low":

            if (
                recent_low is None
                or not np.isfinite(recent_low)
                or recent_low <= 0
            ):
                return False

            rise_pct = (
                (current_price - recent_low)
                / recent_low
            ) * 100.0

            return rise_pct >= threshold

        if operator == "above":

            return value >= threshold

        if operator == "below":

            return value <= threshold

        return False