from __future__ import annotations

from datetime import datetime
from typing import Any


class PaperPortfolioService:

    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def unrealized_for_position(position: dict, mark_price: float) -> float:
        quantity = float(position.get("quantity") or 0)
        average = float(position.get("average_entry_price") or 0)
        return (mark_price - average) * quantity

    def mark_to_market(self, session: dict, prices: dict[int, float], timestamp: datetime | None = None) -> dict[str, Any]:
        positions = self.repository.get_positions(int(session["id"]))
        total_unrealized = 0.0
        for position in positions:
            instrument_id = int(position["instrument_id"])
            mark = float(prices.get(instrument_id, position.get("current_price") or 0))
            qty = float(position.get("quantity") or 0)
            avg = float(position.get("average_entry_price") or 0)
            unrealized = (mark - avg) * qty if qty else 0.0
            total_unrealized += unrealized
            side = "long" if qty > 0 else "short" if qty < 0 else "flat"
            self.repository.upsert_position(
                session_id=int(session["id"]), instrument_id=instrument_id,
                quantity=qty, side=side, average_entry_price=avg, current_price=mark,
                realized_pnl=float(position.get("realized_pnl") or 0),
                unrealized_pnl=unrealized,
                entry_timestamp=position.get("entry_timestamp"),
                entry_fees=float(position.get("entry_fees") or 0),
            )

        cash = float(session.get("cash") or session.get("initial_capital") or 0)
        realized = float(session.get("realized_pnl") or 0)
        if str(session.get("principle", "")) == "rule_based":
            market_value = sum(
                float(position.get("quantity") or 0) * float(prices.get(
                    int(position["instrument_id"]), position.get("current_price") or 0
                )) for position in positions
            )
            equity = cash + market_value
        else:
            equity = cash + total_unrealized
        self.repository.update_session_portfolio(
            int(session["id"]), cash=cash, realized_pnl=realized,
            unrealized_pnl=total_unrealized, equity=equity, timestamp=timestamp,
        )
        return {
            "cash": cash,
            "realized_pnl": realized,
            "unrealized_pnl": total_unrealized,
            "equity": equity,
            "positions": self.repository.get_positions(int(session["id"])),
        }
