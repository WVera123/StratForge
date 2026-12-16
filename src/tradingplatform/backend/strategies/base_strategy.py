from abc import ABC, abstractmethod

import pandas as pd


TRADE_DIRECTIONS = ("both", "long", "short")


class BaseStrategy(ABC):
    @staticmethod
    def allowed_directions(parameters) -> tuple[bool, bool]:
        # (long allowed, short allowed) from the trade_direction parameter.
        direction = str(getattr(parameters, "trade_direction", "both") or "both").lower()
        if direction not in TRADE_DIRECTIONS:
            direction = "both"
        return direction != "short", direction != "long"

    @abstractmethod
    def run(self, df: pd.DataFrame, parameters):
        """Generate trading signals for the supplied market data."""
        raise NotImplementedError
