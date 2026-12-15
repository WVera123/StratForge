from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from modules.execution.costs import margin_cost
from modules.execution.fill_model import base_price
from modules.execution.models import CostModel, Fill, Quote
from modules.execution.venue import SIMULATED_VENUE, ExecutionVenue, OrderRequest

EPSILON = 1e-12

logger = logging.getLogger(__name__)


@dataclass
class Position:
    instrument_id: int
    quantity: float = 0.0  # signed: >0 long, <0 short
    average_entry_price: float = 0.0
    entry_fees: float = 0.0  # fees paid on the still-open part
    entry_timestamp: datetime | None = None
    realized_pnl: float = 0.0
    current_price: float = 0.0

    @property
    def direction(self) -> int:
        if self.quantity > EPSILON:
            return 1
        if self.quantity < -EPSILON:
            return -1
        return 0

    @property
    def side(self) -> str:
        return {1: "long", -1: "short"}.get(self.direction, "flat")

    def gross_unrealized(self, mark: float | None = None) -> float:
        if self.direction == 0:
            return 0.0
        price = self.current_price if mark is None else mark
        return (price - self.average_entry_price) * self.quantity

    def net_unrealized(self, mark: float | None = None) -> float:
        if self.direction == 0:
            return 0.0
        return self.gross_unrealized(mark) - self.entry_fees


class Portfolio:
    #Cash and position accounting shared by backtest, paper and live trading.

    #Spot accounts (rule-based, long only) pay the full position value in cash.
    #Other accounts (trend following, mean reversion, pairs) may go short:
    #cash only changes by fees and realised PnL, and equity adds unrealised PnL.

    def __init__(
        self,
        initial_capital: float,
        *,
        cash: float | None = None,
        realized_pnl: float = 0.0,
        is_spot: bool = False,
        positions: dict[int, Position] | None = None,
        margin_rates: dict[int, tuple[float, float]] | None = None,
        as_of: datetime | None = None,
    ):
        self.initial_capital = float(initial_capital)
        self.cash = float(initial_capital if cash is None else cash)
        self.realized_pnl = float(realized_pnl)
        self.is_spot = bool(is_spot)
        self.positions: dict[int, Position] = dict(positions or {})
        # Margin opening and rollover rate per instrument, for the margin fees
        # an open short has built up so far (6.2.2).
        self.margin_rates: dict[int, tuple[float, float]] = {
            int(k): (float(v[0]), float(v[1])) for k, v in (margin_rates or {}).items()
        }
        # The moment of the latest mark or fill: the end of the accrual period.
        self.as_of = as_of
        # Opening orders not placed because they were below the exchange minimum.
        self.skipped_order_details: list[dict] = []

    @property
    def skipped_orders(self) -> int:
        return len(self.skipped_order_details)

    # ------------------------------------------------------------------ state
    def position(self, instrument_id: int) -> Position:
        instrument_id = int(instrument_id)
        if instrument_id not in self.positions:
            self.positions[instrument_id] = Position(instrument_id=instrument_id)
        return self.positions[instrument_id]

    def market_value(self) -> float:
        return sum(p.quantity * p.current_price for p in self.positions.values())

    def gross_unrealized(self) -> float:
        return sum(p.gross_unrealized() for p in self.positions.values())

    def accrued_margin(self, position: Position) -> float:
        # Opening fee plus the rollover fees an open short has built up until
        # as_of. Kraken charges them while the short is open; the Portfolio
        # books them when it closes, so until then they count as unrealised.
        if self.is_spot or position.direction >= 0:
            return 0.0
        open_rate, rollover_rate = self.margin_rates.get(position.instrument_id, (0.0, 0.0))
        return margin_cost(
            position.average_entry_price * abs(position.quantity),
            position.entry_timestamp, self.as_of, open_rate, rollover_rate,
        )

    def total_accrued_margin(self) -> float:
        return sum(self.accrued_margin(p) for p in self.positions.values())

    def position_net_unrealized(self, position: Position) -> float:
        return position.net_unrealized() - self.accrued_margin(position)

    def net_unrealized(self) -> float:
        return sum(self.position_net_unrealized(p) for p in self.positions.values())

    def equity(self) -> float:
        if self.is_spot:
            return self.cash + self.market_value()
        return self.cash + self.gross_unrealized() - self.total_accrued_margin()

    def has_open_position(self) -> bool:
        return any(p.direction != 0 for p in self.positions.values())

    def exposure_percentage(self, equity: float | None = None) -> float:
        if equity is None:
            equity = self.equity()
        if equity <= 0:
            return 0.0
        exposure = sum(abs(p.quantity * p.current_price) for p in self.positions.values())
        return exposure / equity * 100.0

    def update_prices(self, prices: dict[int, float], timestamp: datetime | None = None) -> None:
        # Update mark prices only; the backtest calls this every candle and
        # does not need the snapshot.
        for instrument_id, price in prices.items():
            if price and price > 0:
                self.position(instrument_id).current_price = float(price)
        if timestamp is not None:
            self.as_of = timestamp

    def mark(self, prices: dict[int, float], timestamp: datetime | None = None) -> dict:
        #Update mark prices and return a portfolio snapshot.
        self.update_prices(prices, timestamp)
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "cash": self.cash,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.net_unrealized(),
            "gross_unrealized_pnl": self.gross_unrealized(),
            "accrued_margin_fees": self.total_accrued_margin(),
            "equity": self.equity(),
            "has_open_position": self.has_open_position(),
        }

    # ----------------------------------------------------------- accounting
    def apply_fill(self, fill: Fill) -> dict | None:
        #Book one fill. Returns the closed trade (dict) when the fill reduces
        #or closes a position, otherwise None.

        position = self.position(fill.instrument_id)
        direction = fill.direction
        quantity = abs(fill.quantity)

        if quantity <= EPSILON or fill.price <= 0:
            return None

        if fill.timestamp is not None:
            self.as_of = fill.timestamp
        if "margin_open_rate" in fill.extra or "margin_rollover_rate" in fill.extra:
            self.margin_rates[int(fill.instrument_id)] = (
                float(fill.extra.get("margin_open_rate", 0.0) or 0.0),
                float(fill.extra.get("margin_rollover_rate", 0.0) or 0.0),
            )

        old_qty = position.quantity
        old_direction = position.direction
        remaining = quantity
        remaining_fee = fill.fee
        closed_trade = None
        margin_fee = 0.0

        # 1. An opposite fill first closes (part of) the existing position.
        if old_direction and old_direction != direction:
            closed_qty = min(abs(old_qty), remaining)
            entry_fee_part = position.entry_fees * (closed_qty / abs(old_qty))
            taker_fee_part = fill.fee * (closed_qty / quantity)
            exit_fee_part = taker_fee_part
            if old_direction < 0 and not self.is_spot:
                # A short is borrowed through spot margin: the opening fee and
                # the rollover fees are paid when it closes (6.2.2).
                margin_fee = margin_cost(
                    position.average_entry_price * closed_qty, position.entry_timestamp, fill.timestamp,
                    fill.extra.get("margin_open_rate", 0.0), fill.extra.get("margin_rollover_rate", 0.0),
                )
                exit_fee_part += margin_fee
            gross_pnl = (fill.price - position.average_entry_price) * old_direction * closed_qty
            net_pnl = gross_pnl - entry_fee_part - exit_fee_part

            if self.is_spot:
                # Selling a fully paid long position returns the proceeds.
                self.cash += fill.price * closed_qty - exit_fee_part
            else:
                self.cash += gross_pnl - exit_fee_part

            self.realized_pnl += net_pnl
            position.realized_pnl += net_pnl

            closed_trade = {
                "instrument_id": position.instrument_id,
                "side": "long" if old_direction > 0 else "short",
                "quantity": closed_qty,
                "entry_price": position.average_entry_price,
                "exit_price": fill.price,
                "entry_timestamp": position.entry_timestamp or fill.timestamp,
                "exit_timestamp": fill.timestamp,
                "gross_pnl": gross_pnl,
                "fees": entry_fee_part + exit_fee_part,
                "net_pnl": net_pnl,
                "exit_reason": fill.signal,
            }

            position.quantity = old_qty - old_direction * closed_qty
            position.entry_fees -= entry_fee_part
            remaining -= closed_qty
            remaining_fee -= taker_fee_part

            if abs(position.quantity) <= EPSILON:
                position.quantity = 0.0
                position.average_entry_price = 0.0
                position.entry_fees = 0.0
                position.entry_timestamp = None

        # 2. Whatever is left opens or adds to a position in the fill direction.
        if remaining > EPSILON:
            old_abs = abs(position.quantity)
            new_abs = old_abs + remaining
            position.average_entry_price = (
                (position.average_entry_price * old_abs + fill.price * remaining) / new_abs
            )
            if old_abs <= EPSILON:
                position.entry_timestamp = fill.timestamp
            position.quantity = direction * new_abs
            position.entry_fees += remaining_fee

            if self.is_spot and direction > 0:
                self.cash -= fill.price * remaining + remaining_fee
            else:
                self.cash -= remaining_fee

        position.current_price = fill.price
        # The margin fee is part of the costs of this fill, so it shows up in
        # the order and in the cost totals of backtest and paper trading.
        if margin_fee > 0:
            fill.fee += margin_fee
            fill.extra["margin_fee"] = margin_fee
        return closed_trade

    # ------------------------------------------------------------- decisions
    def rebalance(
        self,
        *,
        instrument_id: int,
        target: int,
        reference_price: float,
        timestamp: datetime,
        signal: str,
        costs: CostModel,
        allocation_fraction: float,
        sizing: str = "fixed",
        quote: Quote | None = None,
        allocation_base: float | None = None,
        venue: ExecutionVenue | None = None,
    ) -> tuple[list[Fill], list[dict]]:
        #Move the position in `instrument_id` to `target` (1 long, -1 short, 0 flat).
        #Closes the current position first; a reversal then opens the new
        #position as a second order. Returns (fills, closed trades).
        if reference_price <= 0 or target not in (-1, 0, 1):
            return [], []

        position = self.position(instrument_id)

        if position.direction == target:
            return [], []

        if allocation_base is None:
            allocation_base = self.equity()

        if venue is None:
            venue = SIMULATED_VENUE

        fills: list[Fill] = []
        trades: list[dict] = []

        if position.direction != 0:
            close_side = "sell" if position.direction > 0 else "buy"
            fill = venue.submit(OrderRequest(
                instrument_id=int(instrument_id),
                side=close_side,
                quantity=abs(position.quantity),
                reference_price=reference_price,
                quote=quote,
                costs=costs,
                timestamp=timestamp,
                signal=signal,
            ))
            if fill is None:
                # The close is still pending at the venue: the new position
                # is not opened until the close is known (ATN-12).
                return fills, trades
            trade = self.apply_fill(fill)
            fills.append(fill)
            if trade:
                trades.append(trade)

        if target != 0:
            open_side = "buy" if target > 0 else "sell"

            if self.is_spot and sizing == "compounding":
                capital = self.cash
            elif sizing == "compounding":
                capital = allocation_base
            else:
                capital = self.initial_capital

            if not self.is_spot:
                # No leverage: a position is never larger than the equity the
                # account still has. Without this cap "fixed" sizing would keep
                # opening initial-capital-sized positions after losses, and
                # equity could fall far below zero.
                capital = min(capital, max(0.0, allocation_base))

            notional = max(0.0, capital * float(allocation_fraction))

            if self.is_spot:
                # Never spend more cash than available, including costs.
                max_affordable = (
                    self.cash / ((1.0 + costs.slippage_rate) * (1.0 + costs.taker_fee_rate))
                    if self.cash > 0
                    else 0.0
                )
                notional = min(notional, max_affordable)

            price_before_slippage, _ = base_price(
                open_side, reference_price, quote, costs.spread_for(instrument_id) / 2.0
            )
            limits = costs.limits_for(instrument_id)
            quantity = limits.round_quantity(
                notional / price_before_slippage if price_before_slippage > 0 else 0.0
            )

            # An order below the exchange minimum would be rejected, so it is
            # not placed: the position stays flat until the next signal.
            if quantity > EPSILON and not limits.allows(quantity, price_before_slippage):
                self.skipped_order_details.append({
                    "instrument_id": int(instrument_id),
                    "side": open_side,
                    "quantity": quantity,
                    "price": price_before_slippage,
                    "order_value": quantity * price_before_slippage,
                    "min_quantity": limits.min_quantity,
                    "min_cost": limits.min_cost,
                    "timestamp": timestamp,
                })
                logger.info(
                    "Order for instrument %s skipped: %.8f at %.8f is below the minimum order.",
                    instrument_id, quantity, price_before_slippage,
                )
                quantity = 0.0

            if quantity > EPSILON:
                fill = venue.submit(OrderRequest(
                    instrument_id=int(instrument_id),
                    side=open_side,
                    quantity=quantity,
                    reference_price=reference_price,
                    quote=quote,
                    costs=costs,
                    timestamp=timestamp,
                    signal=signal,
                ))
                if fill is not None:
                    self.apply_fill(fill)
                    fills.append(fill)

        return fills, trades

    def rebalance_pair(
        self,
        *,
        instrument1: int,
        instrument2: int,
        target: int,
        price1: float,
        price2: float,
        hedge_ratio: float,
        timestamp: datetime,
        signal: str,
        costs: CostModel,
        allocation_fraction: float,
        sizing: str = "fixed",
        quote1: Quote | None = None,
        quote2: Quote | None = None,
        venue: ExecutionVenue | None = None,
    ) -> tuple[list[Fill], list[dict]]:
        #Long spread = long leg 1 / short leg 2 (and the reverse for short).
        hedge_ratio = float(hedge_ratio or 1.0)
        if hedge_ratio == 0:
            hedge_ratio = 1.0

        base = self.equity()
        denominator = 1.0 + abs(hedge_ratio)
        leg1_fraction = allocation_fraction / denominator
        leg2_fraction = allocation_fraction * abs(hedge_ratio) / denominator

        fills1, trades1 = self.rebalance(
            instrument_id=instrument1, target=target, reference_price=price1,
            timestamp=timestamp, signal=signal, costs=costs,
            allocation_fraction=leg1_fraction, sizing=sizing, quote=quote1,
            allocation_base=base, venue=venue,
        )
        fills2, trades2 = self.rebalance(
            instrument_id=instrument2, target=-target if target else 0,
            reference_price=price2, timestamp=timestamp, signal=signal,
            costs=costs, allocation_fraction=leg2_fraction, sizing=sizing,
            quote=quote2, allocation_base=base, venue=venue,
        )
        return fills1 + fills2, trades1 + trades2
