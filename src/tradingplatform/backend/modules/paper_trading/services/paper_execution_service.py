
from __future__ import annotations

from datetime import datetime


class PaperExecutionService:
    def __init__(self, repository, portfolio_service):
        self.repository = repository
        self.portfolio_service = portfolio_service

    @staticmethod
    def _setting(settings: dict, camel: str, snake: str, default=0.0) -> float:
        value = settings.get(camel)
        if value is None:
            value = settings.get(snake, default)
        return float(value or 0.0)

    @staticmethod
    def _rate(value: float) -> float:
        # Settings are expressed as percentages:
        # 0.045 means 0.045%, not 4.5%.
        return float(value) / 100.0

    @staticmethod
    def _session_number(session: dict, key: str, fallback_key: str) -> float:
        value = session.get(key)
        if value is None:
            value = session.get(fallback_key, 0)
        return float(value or 0.0)

    def _execution_costs(
        self,
        settings: dict,
        reference_price: float,
        quantity: float,
        side: str,
    ):
        # All orders created by this service are market orders.
        # Therefore, charge the taker fee only.
        taker_rate = self._rate(
            self._setting(settings, "takerFee", "taker_fee")
        )

        slippage_rate = self._rate(
            self._setting(settings, "slippage", "slippage_rate")
        )

        fill = reference_price * (
            1 + slippage_rate if side == "buy" else 1 - slippage_rate
        )

        notional = abs(fill * quantity)
        fee = notional * taker_rate
        slippage_cost = abs(fill - reference_price) * abs(quantity)

        return fill, fee, slippage_cost

    def _current_position(
        self,
        session_id: int,
        instrument_id: int,
        conn=None,
    ) -> dict:
        for position in self.repository.get_positions(session_id, conn=conn):
            if int(position["instrument_id"]) == int(instrument_id):
                return position

        return {
            "instrument_id": instrument_id,
            "quantity": 0.0,
            "side": "flat",
            "average_entry_price": 0.0,
            "current_price": 0.0,
            "realized_pnl": 0.0,
            "unrealized_pnl": 0.0,
            "entry_timestamp": None,
            "entry_fees": 0.0,
        }

    def _recalculate_portfolio(
        self,
        session: dict,
        candle_timestamp: datetime,
        cash: float,
        realized_total: float,
        is_spot_account: bool,
        conn=None,
    ) -> dict:
        """
        Recalculate portfolio values using the latest stored position prices.

        Position quantities are signed:
            positive = long
            negative = short

        unrealized_pnl stored on positions and the session is net of
        the entry fee already paid on the still-open position.

        Equity uses gross unrealized PnL because entry fees have already
        been deducted from cash.
        """
        session_id = int(session["id"])
        positions = self.repository.get_positions(session_id, conn=conn)

        gross_unrealized = 0.0
        net_unrealized = 0.0
        market_value = 0.0

        for position in positions:
            quantity = float(position.get("quantity") or 0.0)
            average_entry = float(
                position.get("average_entry_price") or 0.0
            )
            mark_price = float(position.get("current_price") or 0.0)
            entry_fees = float(position.get("entry_fees") or 0.0)

            gross_position_pnl = (
                (mark_price - average_entry) * quantity
                if quantity != 0
                else 0.0
            )

            # Entry fees have already been paid, but are included here
            # so the displayed unrealised PnL reflects their cost.
            net_position_pnl = (
                gross_position_pnl - entry_fees
                if quantity != 0
                else 0.0
            )

            gross_unrealized += gross_position_pnl
            net_unrealized += net_position_pnl
            market_value += quantity * mark_price

            side = (
                "long" if quantity > 0
                else "short" if quantity < 0
                else "flat"
            )

            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=int(position["instrument_id"]),
                quantity=quantity,
                side=side,
                average_entry_price=average_entry,
                current_price=mark_price,
                realized_pnl=float(position.get("realized_pnl") or 0.0),
                unrealized_pnl=net_position_pnl,
                entry_timestamp=position.get("entry_timestamp"),
                entry_fees=entry_fees,
                conn=conn,
            )

        if is_spot_account:
            equity = cash + market_value
        else:
            equity = cash + gross_unrealized

        self.repository.update_session_portfolio(
            session_id,
            cash=cash,
            realized_pnl=realized_total,
            unrealized_pnl=net_unrealized,
            equity=equity,
            timestamp=candle_timestamp,
            conn=conn,
        )

        return {
            "cash": cash,
            "realized_pnl": realized_total,
            "unrealized_pnl": net_unrealized,
            "gross_unrealized_pnl": gross_unrealized,
            "equity": equity,
        }

    def _execute_target(
        self,
        session: dict,
        instrument_id: int,
        target: int,
        reference_price: float,
        candle_timestamp: datetime,
        signal: str,
        allocation_base: float,
        allocation_fraction: float,
        sizing: str,
        conn=None,
    ) -> dict | None:
        if reference_price <= 0 or target not in {-1, 0, 1}:
            return None

        session_id = int(session["id"])
        settings = session.get("settings") or {}
        is_spot_account = str(session.get("principle", "")) == "rule_based"

        position = self._current_position(
            session_id,
            instrument_id,
            conn=conn,
        )

        old_qty = float(position.get("quantity") or 0.0)
        old_direction = (
            1 if old_qty > 0
            else -1 if old_qty < 0
            else 0
        )

        cash = self._session_number(
            session,
            "cash",
            "initial_capital",
        )
        realized_total = float(session.get("realized_pnl") or 0.0)

        position_realized_pnl = float(
            position.get("realized_pnl") or 0.0
        )

        average_entry_price = float(
            position.get("average_entry_price") or 0.0
        )
        entry_fees = float(position.get("entry_fees") or 0.0)

        # A repeated signal in the same direction does not open another
        # position. It updates the latest market price and PnL.
        if old_direction == target:
            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=instrument_id,
                quantity=old_qty,
                side=(
                    "long" if old_qty > 0
                    else "short" if old_qty < 0
                    else "flat"
                ),
                average_entry_price=average_entry_price,
                current_price=reference_price,
                realized_pnl=position_realized_pnl,
                unrealized_pnl=(
                    (reference_price - average_entry_price) * old_qty
                    - entry_fees
                    if old_qty != 0
                    else 0.0
                ),
                entry_timestamp=position.get("entry_timestamp"),
                entry_fees=entry_fees,
                conn=conn,
            )

            self._recalculate_portfolio(
                session=session,
                candle_timestamp=candle_timestamp,
                cash=cash,
                realized_total=realized_total,
                is_spot_account=is_spot_account,
                conn=conn,
            )
            return None

        # Close the existing position before opening a position in the
        # opposite direction.
        if old_direction != 0:
            close_side = "sell" if old_qty > 0 else "buy"

            fill, exit_fee, exit_slippage = self._execution_costs(
                settings,
                reference_price,
                abs(old_qty),
                close_side,
            )

            gross_pnl = (fill - average_entry_price) * old_qty

            # Both entry and exit fees are included in the realised PnL.
            net_realized_pnl = gross_pnl - entry_fees - exit_fee

            if is_spot_account:
                # Spot: return the sale proceeds to cash.
                cash += fill * abs(old_qty) - exit_fee
            else:
                # Derivatives/paper shorting: settle the position's PnL.
                cash += gross_pnl - exit_fee

            realized_total += net_realized_pnl
            position_realized_pnl += net_realized_pnl

            self.repository.create_order(
                session_id=session_id,
                instrument_id=instrument_id,
                candle_timestamp=candle_timestamp,
                side=close_side,
                quantity=abs(old_qty),
                signal=signal,
                reference_price=reference_price,
                fill_price=fill,
                fee=exit_fee,
                slippage=exit_slippage,
                status="filled",
                conn=conn,
            )

            entry_timestamp = (
                position.get("entry_timestamp") or candle_timestamp
            )

            self.repository.create_trade(
                session_id=session_id,
                instrument_id=instrument_id,
                side="long" if old_qty > 0 else "short",
                quantity=abs(old_qty),
                entry_price=average_entry_price,
                exit_price=fill,
                entry_timestamp=entry_timestamp,
                exit_timestamp=candle_timestamp,
                gross_pnl=gross_pnl,
                fees=entry_fees + exit_fee,
                net_pnl=net_realized_pnl,
                exit_reason=signal,
                conn=conn,
            )

            # The old position is now fully closed.
            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=instrument_id,
                quantity=0.0,
                side="flat",
                average_entry_price=0.0,
                current_price=fill,
                realized_pnl=position_realized_pnl,
                unrealized_pnl=0.0,
                entry_timestamp=None,
                entry_fees=0.0,
                conn=conn,
            )

        # Open a new position if the target is long or short.
        if target != 0:
            if is_spot_account and sizing == "compounding":
                base = cash
            else:
                base = (
                    allocation_base
                    if sizing == "compounding"
                    else float(session["initial_capital"])
                )

            notional = max(0.0, base * allocation_fraction)
            open_side = "buy" if target > 0 else "sell"

            # Rule-based strategies use long-only spot positions.
            if is_spot_account:
                taker_rate = self._rate(
                    self._setting(settings, "takerFee", "taker_fee")
                )
                slippage_rate = self._rate(
                    self._setting(settings, "slippage", "slippage_rate")
                )

                max_affordable = (
                    cash / (
                        (1.0 + slippage_rate)
                        * (1.0 + taker_rate)
                    )
                    if cash > 0
                    else 0.0
                )

                notional = min(notional, max_affordable)

            quantity = (
                notional / reference_price
                if reference_price > 0
                else 0.0
            )

            if quantity <= 0:
                # If an existing position was closed immediately before this
                # attempted reversal, persist the updated portfolio as well.
                return self._recalculate_portfolio(
                    session=session,
                    candle_timestamp=candle_timestamp,
                    cash=cash,
                    realized_total=realized_total,
                    is_spot_account=is_spot_account,
                    conn=conn,
                )

            fill, fee, slippage_cost = self._execution_costs(
                settings,
                reference_price,
                quantity,
                open_side,
            )

            if is_spot_account:
                cash -= fill * quantity + fee
            else:
                cash -= fee

            signed_quantity = quantity if target > 0 else -quantity

            self.repository.create_order(
                session_id=session_id,
                instrument_id=instrument_id,
                candle_timestamp=candle_timestamp,
                side=open_side,
                quantity=quantity,
                signal=signal,
                reference_price=reference_price,
                fill_price=fill,
                fee=fee,
                slippage=slippage_cost,
                status="filled",
                conn=conn,
            )

            # A new position starts at the actual execution price.
            # If this is a reversal, the old position's realised PnL
            # is retained while its entry details are reset.
            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=instrument_id,
                quantity=signed_quantity,
                side="long" if target > 0 else "short",
                average_entry_price=fill,
                current_price=fill,
                realized_pnl=position_realized_pnl,
                unrealized_pnl=-fee,
                entry_timestamp=candle_timestamp,
                entry_fees=fee,
                conn=conn,
            )

        return self._recalculate_portfolio(
            session=session,
            candle_timestamp=candle_timestamp,
            cash=cash,
            realized_total=realized_total,
            is_spot_account=is_spot_account,
            conn=conn,
        )

    def execute_signal(
        self,
        session: dict,
        *,
        instrument_id: int,
        signal: str,
        reference_price: float,
        candle_timestamp: datetime,
        allocation_fraction: float | None = None,
    ) -> dict | None:
        signal = str(signal or "hold").lower()
        principle = str(session.get("principle", ""))

        if principle == "rule_based":
            target = (
                1 if signal == "buy"
                else 0 if signal == "sell" or signal.startswith("exit")
                else None
            )
        else:
            target = (
                1 if signal in {"long", "buy"}
                else -1 if signal == "short"
                else 0 if signal.startswith("exit") or signal == "sell"
                else None
            )

        if target is None:
            return None

        settings = session.get("settings") or {}

        sizing = str(
            settings.get(
                "positionSizing",
                settings.get("position_sizing", "fixed"),
            )
        )

        allocation = allocation_fraction
        if allocation is None:
            allocation = self._setting(
                settings,
                "positionAllocation",
                "position_allocation",
                1.0,
            )

        with self.repository.transaction() as conn:
            return self._execute_target(
                session=session,
                instrument_id=instrument_id,
                target=target,
                reference_price=float(reference_price),
                candle_timestamp=candle_timestamp,
                signal=signal,
                allocation_base=self._session_number(
                    session,
                    "equity",
                    "initial_capital",
                ),
                allocation_fraction=float(allocation),
                sizing=sizing,
                conn=conn,
            )

    def execute_pair_signal(
        self,
        session: dict,
        *,
        signal: str,
        instrument1: int,
        instrument2: int,
        price1: float,
        price2: float,
        hedge_ratio: float,
        candle_timestamp: datetime,
    ) -> list[dict]:
        signal = str(signal or "hold").lower()

        target = (
            1 if signal in {"long", "buy"}
            else -1 if signal == "short"
            else 0 if signal.startswith("exit") or signal == "sell"
            else None
        )

        if target is None:
            return []

        if price1 <= 0 or price2 <= 0:
            raise ValueError("Both pair prices must be greater than zero.")

        hedge_ratio = float(hedge_ratio)
        if hedge_ratio == 0:
            raise ValueError(
                "The pair-trading hedge ratio cannot be zero."
            )

        settings = dict(session.get("settings") or {})
        pair_session = dict(session)
        pair_session["settings"] = settings

        allocation = self._setting(
            settings,
            "positionAllocation",
            "position_allocation",
            1.0,
        )

        sizing = str(
            settings.get(
                "positionSizing",
                settings.get("position_sizing", "fixed"),
            )
        )

        base = self._session_number(
            session,
            "equity",
            "initial_capital",
        )

        denominator = 1.0 + abs(hedge_ratio)
        leg1_fraction = allocation / denominator
        leg2_fraction = (
            allocation * abs(hedge_ratio) / denominator
        )

        with self.repository.transaction() as conn:
            first = self._execute_target(
                pair_session,
                instrument1,
                target,
                float(price1),
                candle_timestamp,
                signal,
                base,
                leg1_fraction,
                sizing,
                conn=conn,
            )

            fresh_session = self.repository.get_session(
                int(session["id"]),
                conn=conn,
            )

            if fresh_session is None:
                raise ValueError("Paper-trading session was not found.")

            fresh_session["settings"] = settings

            second_target = -target if target else 0

            second = self._execute_target(
                fresh_session,
                instrument2,
                second_target,
                float(price2),
                candle_timestamp,
                signal,
                base,
                leg2_fraction,
                sizing,
                conn=conn,
            )

            return [
                item
                for item in (first, second)
                if item is not None
            ]
