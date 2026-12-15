from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from typing import Any

from modules.trading.services.session_state import (
    load_portfolio, margin_rates_for, persist_portfolio, session_instruments,
)


class SessionPortfolioService:
    # Marks a session's positions to market with the shared Portfolio
    # (modules.execution.portfolio), the same accounting as the backtest.

    def __init__(self, repository, currencies_fn=None):
        self.repository = repository
        self.currencies_fn = currencies_fn

    @contextmanager
    def _transaction(self, conn=None):
        if conn is not None:
            yield conn
        else:
            with self.repository.transaction() as new_conn:
                yield new_conn

    def mark_to_market(
        self,
        session: dict,
        prices: dict[int, float],
        timestamp: datetime | None = None,
        conn=None,
    ) -> dict[str, Any]:
        session_id = int(session["id"])

        with self._transaction(conn) as tx:
            # Read the session inside the transaction so values written by an
            # order in the same transaction are not overwritten.
            current = self.repository.get_session(session_id, conn=tx) or session
            portfolio = load_portfolio(
                current, self.repository.get_positions(session_id, conn=tx),
                margin_rates_for(session_instruments(current), self.currencies_fn),
            )
            portfolio.mark({int(k): float(v) for k, v in prices.items()}, timestamp)

            snapshot = persist_portfolio(
                self.repository,
                session_id,
                portfolio,
                timestamp=timestamp,
                conn=tx,
            )
            snapshot["positions"] = self.repository.get_positions(session_id, conn=tx)

        return snapshot
