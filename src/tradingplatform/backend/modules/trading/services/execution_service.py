from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime

from modules.execution.models import CostModel, Quote
from modules.execution.order_limits import resolve_order_limits, symbol_for
from modules.execution.signals import signal_to_target
from modules.execution.venue import SimulatedVenue
from modules.trading.services.session_state import (
    load_portfolio, margin_rates_for, persist_portfolio, session_instruments,
)


class SessionExecutionService:
    # Executes strategy signals for a trading session (paper or live).
    #
    # Order sizing and portfolio accounting come from modules.execution - the
    # same code the event-driven backtest uses. How an order is executed is
    # decided by the venue: the SimulatedVenue (ask for buys, bid for sells)
    # for paper trading, a venue that records the order for live sessions. This class
    # only adds locking and persistence.

    def __init__(self, repository, portfolio_service=None, currencies_fn=None, venue=None):
        self.repository = repository
        self.portfolio_service = portfolio_service
        # Returns the instruments (id, symbol) for the exchange minimum order rules.
        self.currencies_fn = currencies_fn
        self.venue = venue or SimulatedVenue()

    def _costs(self, settings: dict, spread_rates, *instrument_ids) -> CostModel:
        limits = resolve_order_limits(instrument_ids, self.currencies_fn)
        return CostModel.from_settings(settings).with_spreads(spread_rates).with_order_limits(limits)

    def _load_portfolio(self, session: dict, tx):
        return load_portfolio(
            session, self.repository.get_positions(int(session["id"]), conn=tx),
            margin_rates_for(session_instruments(session), self.currencies_fn),
        )

    @contextmanager
    def _transaction(self, conn=None):
        # Reuse the caller's transaction, or open a new one.
        if conn is not None:
            yield conn
        else:
            with self.repository.transaction() as new_conn:
                yield new_conn

    def _lock_session(self, session: dict, conn, require_running: bool) -> dict | None:
        # Re-read the session with a row lock inside the transaction, so
        # cash/positions cannot be overwritten by a concurrent stop or candle.
        locked = self.repository.get_session(int(session["id"]), conn=conn, for_update=True)

        if locked is None:
            raise ValueError("Trading session was not found.")

        if require_running and locked.get("status") != "running":
            return None

        return locked

    def _log_skipped_orders(self, session_id: int, portfolio, conn) -> None:
        # An order below the exchange minimum is not placed (research document
        # 6.2.3); it is logged as activity so the frontend can warn the user.
        for skipped in portfolio.skipped_order_details:
            symbol = symbol_for(skipped["instrument_id"], self.currencies_fn) or f"instrument {skipped['instrument_id']}"
            base = symbol.split("/")[0]
            description = (
                f"{skipped['side'].capitalize()} order for {symbol} not placed: "
                f"{skipped['quantity']:.8f} {base} (value {skipped['order_value']:.2f}) is below the minimum order "
                f"of {skipped['min_quantity']:g} {base} and a value of {skipped['min_cost']:.2f}. "
                "Increase the initial capital or the position allocation."
            )
            self.repository.add_activity(session_id, "order_skipped", description, conn=conn)

    @staticmethod
    def _allocation(settings: dict) -> float:
        value = settings.get("positionAllocation", settings.get("position_allocation", 1.0))
        return float(1.0 if value is None else value)

    @staticmethod
    def _sizing(settings: dict) -> str:
        return str(settings.get("positionSizing", settings.get("position_sizing", "fixed")) or "fixed")

    def execute_signal(
        self,
        session: dict,
        *,
        instrument_id: int,
        signal: str,
        reference_price: float,
        candle_timestamp: datetime,
        quote: Quote | None = None,
        allocation_fraction: float | None = None,
        spread_rates: dict[int, float] | None = None,
        signal_id: int | None = None,
        conn=None,
        require_running: bool = False,
    ) -> dict | None:
        target = signal_to_target(session.get("principle"), signal)
        if target is None:
            return None

        with self._transaction(conn) as tx:
            locked = self._lock_session(session, tx, require_running)
            if locked is None:
                return None

            settings = locked.get("settings") or {}
            portfolio = self._load_portfolio(locked, tx)

            fills, trades = portfolio.rebalance(
                instrument_id=int(instrument_id),
                target=target,
                reference_price=float(reference_price),
                timestamp=candle_timestamp,
                signal=str(signal).lower(),
                costs=self._costs(settings, spread_rates, instrument_id),
                allocation_fraction=(
                    self._allocation(settings) if allocation_fraction is None else float(allocation_fraction)
                ),
                sizing=self._sizing(settings),
                quote=quote,
                venue=self.venue,
            )

            portfolio.mark({int(instrument_id): float(reference_price)}, candle_timestamp)
            self._log_skipped_orders(int(locked["id"]), portfolio, tx)

            return persist_portfolio(
                self.repository,
                int(locked["id"]),
                portfolio,
                fills=fills,
                trades=trades,
                timestamp=candle_timestamp,
                signal_id=signal_id,
                conn=tx,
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
        quote1: Quote | None = None,
        quote2: Quote | None = None,
        spread_rates: dict[int, float] | None = None,
        signal_id: int | None = None,
        conn=None,
        require_running: bool = False,
    ) -> list[dict]:
        target = signal_to_target(session.get("principle"), signal)
        if target is None:
            return []

        if price1 <= 0 or price2 <= 0:
            raise ValueError("Both pair prices must be greater than zero.")

        if float(hedge_ratio) == 0:
            raise ValueError("The pair-trading hedge ratio cannot be zero.")

        with self._transaction(conn) as tx:
            locked = self._lock_session(session, tx, require_running)
            if locked is None:
                return []

            settings = locked.get("settings") or {}
            portfolio = self._load_portfolio(locked, tx)

            fills, trades = portfolio.rebalance_pair(
                instrument1=int(instrument1),
                instrument2=int(instrument2),
                target=target,
                price1=float(price1),
                price2=float(price2),
                hedge_ratio=float(hedge_ratio),
                timestamp=candle_timestamp,
                signal=str(signal).lower(),
                costs=self._costs(settings, spread_rates, instrument1, instrument2),
                allocation_fraction=self._allocation(settings),
                sizing=self._sizing(settings),
                quote1=quote1,
                quote2=quote2,
                venue=self.venue,
            )

            portfolio.mark({int(instrument1): float(price1), int(instrument2): float(price2)}, candle_timestamp)
            self._log_skipped_orders(int(locked["id"]), portfolio, tx)

            snapshot = persist_portfolio(
                self.repository,
                int(locked["id"]),
                portfolio,
                fills=fills,
                trades=trades,
                timestamp=candle_timestamp,
                signal_id=signal_id,
                conn=tx,
            )
            return [snapshot] if fills else []
