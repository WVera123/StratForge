from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from modules.execution.fill_model import make_fill
from modules.execution.models import CostModel, Fill, Quote


# Execution venue (research document Automated Trading, 8.1).
#
# The Portfolio decides WHICH order is needed (side and quantity); the venue
# decides HOW it is executed. Backtest and paper trading use the
# SimulatedVenue; live trading will use a KrakenVenue that sends the order to
# the exchange. Everything before the venue (strategy, candle claim, sizing)
# is shared.


@dataclass(frozen=True)
class OrderRequest:
    instrument_id: int
    side: str  # "buy" | "sell"
    quantity: float
    reference_price: float
    quote: Quote | None
    costs: CostModel
    timestamp: datetime
    signal: str


class ExecutionVenue(Protocol):
    # Returns the fill when the order is executed immediately, or None when
    # the outcome is not known yet (a live order that is still pending). The
    # Portfolio only books a fill it has received.
    def submit(self, order: OrderRequest) -> Fill | None: ...


class SimulatedVenue:
    # Fills every order directly and completely: ask for buys, bid for sells,
    # plus slippage, spread and taker fee (fill_model).

    def submit(self, order: OrderRequest) -> Fill:
        return make_fill(
            instrument_id=order.instrument_id,
            side=order.side,
            quantity=order.quantity,
            reference_price=order.reference_price,
            quote=order.quote,
            costs=order.costs,
            timestamp=order.timestamp,
            signal=order.signal,
        )


SIMULATED_VENUE = SimulatedVenue()
