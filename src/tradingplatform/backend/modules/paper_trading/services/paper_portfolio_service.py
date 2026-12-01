
from __future__ import annotations

from datetime import datetime
from typing import Any


class PaperPortfolioService:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def unrealized_for_position(
        position: dict,
        mark_price: float,
        include_entry_fees: bool = True,
    ) -> float:
        """
        Calculate unrealised PnL using signed quantities.

        Positive quantity = long.
        Negative quantity = short.

        When include_entry_fees is True, the entry fee is deducted
        from the displayed unrealised PnL.
        """
        quantity = float(position.get("quantity") or 0.0)
        average = float(
            position.get("average_entry_price") or 0.0
        )
        entry_fees = float(position.get("entry_fees") or 0.0)

        if quantity == 0:
            return 0.0

        gross_pnl = (float(mark_price) - average) * quantity

        if include_entry_fees:
            return gross_pnl - entry_fees

        return gross_pnl

    @staticmethod
    def _session_number(
        session: dict,
        key: str,
        fallback_key: str,
    ) -> float:
        value = session.get(key)

        if value is None:
            value = session.get(fallback_key, 0)

        return float(value or 0.0)

    def mark_to_market(
        self,
        session: dict,
        prices: dict[int, float],
        timestamp: datetime | None = None,
    ) -> dict[str, Any]:
        session_id = int(session["id"])
        is_spot_account = (
            str(session.get("principle", "")) == "rule_based"
        )

        with self.repository.transaction() as conn:
            positions = self.repository.get_positions(
                session_id,
                conn=conn,
            )

            total_gross_unrealized = 0.0
            total_net_unrealized = 0.0
            market_value = 0.0

            for position in positions:
                instrument_id = int(position["instrument_id"])

                mark = float(
                    prices.get(
                        instrument_id,
                        position.get("current_price") or 0.0,
                    )
                )

                quantity = float(
                    position.get("quantity") or 0.0
                )

                average = float(
                    position.get("average_entry_price") or 0.0
                )

                entry_fees = float(
                    position.get("entry_fees") or 0.0
                )

                gross_unrealized = (
                    (mark - average) * quantity
                    if quantity != 0
                    else 0.0
                )

                # Entry fees have already been deducted from cash.
                # Subtract them here for net PnL reporting, but do not
                # subtract them again when calculating equity.
                net_unrealized = (
                    gross_unrealized - entry_fees
                    if quantity != 0
                    else 0.0
                )

                total_gross_unrealized += gross_unrealized
                total_net_unrealized += net_unrealized
                market_value += quantity * mark

                side = (
                    "long" if quantity > 0
                    else "short" if quantity < 0
                    else "flat"
                )

                self.repository.upsert_position(
                    session_id=session_id,
                    instrument_id=instrument_id,
                    quantity=quantity,
                    side=side,
                    average_entry_price=average,
                    current_price=mark,
                    realized_pnl=float(
                        position.get("realized_pnl") or 0.0
                    ),
                    unrealized_pnl=net_unrealized,
                    entry_timestamp=position.get("entry_timestamp"),
                    entry_fees=entry_fees,
                    conn=conn,
                )

            cash = self._session_number(
                session,
                "cash",
                "initial_capital",
            )

            realized = float(
                session.get("realized_pnl") or 0.0
            )

            if is_spot_account:
                # Spot positions are fully funded from cash.
                equity = cash + market_value
            else:
                # For non-spot positions, cash contains realised PnL
                # and fees; gross unrealised PnL is added to equity.
                equity = cash + total_gross_unrealized

            self.repository.update_session_portfolio(
                session_id,
                cash=cash,
                realized_pnl=realized,
                unrealized_pnl=total_net_unrealized,
                equity=equity,
                timestamp=timestamp,
                conn=conn,
            )

            updated_positions = self.repository.get_positions(
                session_id,
                conn=conn,
            )

        return {
            "cash": cash,
            "realized_pnl": realized,
            "unrealized_pnl": total_net_unrealized,
            "gross_unrealized_pnl": total_gross_unrealized,
            "equity": equity,
            "positions": updated_positions,
        }
