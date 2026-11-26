
from __future__ import annotations

from datetime import datetime


class PaperExecutionService:
    def __init__(self, repository, portfolio_service):
        self.repository = repository
        self.portfolio_service = portfolio_service

    @staticmethod
    def _setting(settings: dict, camel: str, snake: str, default=0.0) -> float:
        return float(settings.get(camel, settings.get(snake, default)) or 0.0)

    @staticmethod
    def _rate(value: float) -> float:
        return value / 100.0

    def _execution_costs(
        self,
        settings: dict,
        reference_price: float,
        quantity: float,
        side: str,
    ):
        maker = self._rate(self._setting(settings, "makerFee", "maker_fee"))
        taker = self._rate(self._setting(settings, "takerFee", "taker_fee"))
        slippage_rate = self._rate(
            self._setting(settings, "slippage", "slippage_rate")
        )

        fill = reference_price * (
            1 + slippage_rate if side == "buy" else 1 - slippage_rate
        )
        notional = abs(fill * quantity)
        fee = notional * (maker + taker)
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
            "quantity": 0.0,
            "average_entry_price": 0.0,
            "current_price": 0.0,
            "realized_pnl": 0.0,
            "unrealized_pnl": 0.0,
            "entry_timestamp": None,
            "entry_fees": 0.0,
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

        position = self._current_position(session_id, instrument_id, conn)
        old_qty = float(position.get("quantity") or 0)
        old_direction = 1 if old_qty > 0 else -1 if old_qty < 0 else 0

        cash = float(session.get("cash") or session.get("initial_capital") or 0)
        realized_total = float(session.get("realized_pnl") or 0)

        # Preserve the position's cumulative realised PnL when it is closed and reopened in the opposite direction.
        position_realized_pnl = float(position.get("realized_pnl") or 0)

        if old_direction == target:
            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=instrument_id,
                quantity=old_qty,
                side="long" if old_qty > 0 else "short" if old_qty < 0 else "flat",
                average_entry_price=float(
                    position.get("average_entry_price") or 0
                ),
                current_price=reference_price,
                realized_pnl=position_realized_pnl,
                unrealized_pnl=(
                    reference_price
                    - float(position.get("average_entry_price") or 0)
                ) * old_qty,
                entry_timestamp=position.get("entry_timestamp"),
                entry_fees=float(position.get("entry_fees") or 0),
                conn=conn,
            )
            return None

        # Close an existing position first, including when reversing direction.
        if old_direction != 0:
            close_side = "sell" if old_qty > 0 else "buy"

            fill, exit_fee, exit_slippage = self._execution_costs(
                settings,
                reference_price,
                abs(old_qty),
                close_side,
            )

            gross_pnl = (
                fill - float(position["average_entry_price"])
            ) * old_qty

            entry_fees = float(position.get("entry_fees") or 0)

            # Slippage is already reflected in the simulated fill price. Do not deduct it a second time.
            if is_spot_account:
                cash += fill * abs(old_qty) - exit_fee
            else:
                cash += gross_pnl - exit_fee

            realized_total += gross_pnl
            position_realized_pnl += gross_pnl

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

            entry_ts = position.get("entry_timestamp") or candle_timestamp

            self.repository.create_trade(
                session_id=session_id,
                instrument_id=instrument_id,
                side="long" if old_qty > 0 else "short",
                quantity=abs(old_qty),
                entry_price=float(position["average_entry_price"]),
                exit_price=fill,
                entry_timestamp=entry_ts,
                exit_timestamp=candle_timestamp,
                gross_pnl=gross_pnl,
                fees=entry_fees + exit_fee,
                net_pnl=gross_pnl - entry_fees - exit_fee,
                exit_reason=signal,
                conn=conn,
            )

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
                maker_rate = self._rate(
                    self._setting(settings, "makerFee", "maker_fee")
                )
                taker_rate = self._rate(
                    self._setting(settings, "takerFee", "taker_fee")
                )
                slippage_rate = self._rate(
                    self._setting(settings, "slippage", "slippage_rate")
                )

                max_affordable = (
                    cash
                    / (
                        (1.0 + slippage_rate)
                        * (1.0 + maker_rate + taker_rate)
                    )
                    if cash > 0
                    else 0.0
                )
                notional = min(notional, max_affordable)

            quantity = notional / reference_price if reference_price > 0 else 0.0

            fill, fee, slippage_cost = self._execution_costs(
                settings,
                reference_price,
                quantity,
                open_side,
            )

            if quantity <= 0:
                return None

            if is_spot_account:
                # Fill value includes slippage; deduct the explicit fee separately.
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

            self.repository.upsert_position(
                session_id=session_id,
                instrument_id=instrument_id,
                quantity=signed_quantity,
                side="long" if target > 0 else "short",
                average_entry_price=fill,
                current_price=fill,
                realized_pnl=position_realized_pnl,
                unrealized_pnl=0.0,
                entry_timestamp=candle_timestamp,
                entry_fees=fee,
                conn=conn,
            )

        # Recalculate the portfolio using the updated positions.
        positions = self.repository.get_positions(session_id, conn=conn)
        unrealized = 0.0

        for p in positions:
            qty = float(p.get("quantity") or 0)
            mark = float(p.get("current_price") or 0)
            avg = float(p.get("average_entry_price") or 0)
            unrealized += (mark - avg) * qty

        if is_spot_account:
            market_value = sum(
                float(p.get("quantity") or 0)
                * float(p.get("current_price") or 0)
                for p in positions
            )
            equity = cash + market_value
        else:
            equity = cash + unrealized

        self.repository.update_session_portfolio(
            session_id,
            cash=cash,
            realized_pnl=realized_total,
            unrealized_pnl=unrealized,
            equity=equity,
            timestamp=candle_timestamp,
            conn=conn,
        )

        return {
            "cash": cash,
            "realized_pnl": realized_total,
            "equity": equity,
        }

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
            settings.get("positionSizing", settings.get("position_sizing", "fixed"))
        )

        allocation = allocation_fraction
        if allocation is None:
            allocation = self._setting(
                settings,
                "positionAllocation",
                "position_allocation",
                1.0,
            )

        return self._execute_target(
            session,
            instrument_id,
            target,
            float(reference_price),
            candle_timestamp,
            signal,
            float(session.get("equity") or session.get("initial_capital") or 0),
            float(allocation),
            sizing,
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
            raise ValueError("The pair-trading hedge ratio cannot be zero.")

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
            settings.get("positionSizing", settings.get("position_sizing", "fixed"))
        )
        base = float(
            session.get("equity") or session.get("initial_capital") or 0
        )

        denominator = 1.0 + abs(hedge_ratio)
        leg1_fraction = allocation / denominator
        leg2_fraction = allocation * abs(hedge_ratio) / denominator

        # No fee/slippage multiplication here. Each leg incurs its own normal execution costs, so the combined pair naturally incurs two legs' costs.
        # All writes for both legs and the portfolio update share this transaction.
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

            # Read the updated session from the same transaction. The second leg must use the cash/equity changes made by the first leg.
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
                item for item in (first, second)
                if item is not None
            ]