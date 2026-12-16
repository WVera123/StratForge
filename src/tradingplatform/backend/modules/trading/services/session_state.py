from __future__ import annotations

from datetime import datetime

from modules.execution.models import Fill
from modules.execution.order_limits import resolve_order_limits
from modules.execution.portfolio import Portfolio, Position


# Load and store the shared Portfolio for a trading session.
# All trading decisions and accounting happen in modules.execution; this
# module only translates between that in-memory state and the database.


def _number(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def is_spot_session(session: dict) -> bool:
    return str(session.get("principle", "")) == "rule_based"


def margin_allowed(session: dict) -> bool:
    # A live session started without margin (rule-based or long only) never
    # sends a margin order. Sessions from before this setting count as margin.
    settings = session.get("settings") or {}
    if isinstance(settings, dict) and settings.get("margin") is False:
        return False
    return not is_spot_session(session)


def margin_rates_for(instrument_ids, currencies_fn) -> dict[int, tuple[float, float]]:
    # Kraken's margin opening and rollover rate per instrument (6.2.2).
    limits = resolve_order_limits([i for i in instrument_ids if i is not None], currencies_fn)
    return {
        instrument_id: (limit.margin_open_rate, limit.margin_rollover_rate)
        for instrument_id, limit in limits.items()
    }


def session_instruments(session: dict) -> list[int]:
    return [int(i) for i in (session.get("instrument_id"), session.get("instrument2_id")) if i is not None]


def load_portfolio(
    session: dict,
    position_rows: list[dict],
    margin_rates: dict[int, tuple[float, float]] | None = None,
) -> Portfolio:
    positions = {}
    for row in position_rows:
        instrument_id = int(row["instrument_id"])
        positions[instrument_id] = Position(
            instrument_id=instrument_id,
            quantity=_number(row.get("quantity")),
            average_entry_price=_number(row.get("average_entry_price")),
            entry_fees=_number(row.get("entry_fees")),
            entry_timestamp=row.get("entry_timestamp"),
            realized_pnl=_number(row.get("realized_pnl")),
            current_price=_number(row.get("current_price")),
        )

    initial = _number(session.get("initial_capital"))
    cash = session.get("cash")

    return Portfolio(
        initial,
        cash=initial if cash is None else _number(cash),
        realized_pnl=_number(session.get("realized_pnl")),
        is_spot=is_spot_session(session),
        positions=positions,
        margin_rates=margin_rates,
    )


def persist_portfolio(
    repository,
    session_id: int,
    portfolio: Portfolio,
    *,
    fills: list[Fill] = (),
    trades: list[dict] = (),
    timestamp: datetime | None = None,
    signal_id: int | None = None,
    conn=None,
) -> dict:
    # signal_id: the candle evaluation that produced these fills (None for manual exits).
    for fill in fills:
        repository.create_order(
            session_id=session_id,
            instrument_id=fill.instrument_id,
            candle_timestamp=fill.timestamp,
            side=fill.side,
            quantity=fill.quantity,
            signal=fill.signal,
            reference_price=fill.reference_price,
            fill_price=fill.price,
            fee=fill.fee,
            slippage=fill.slippage_cost,
            bid=fill.bid,
            ask=fill.ask,
            price_source=fill.price_source,
            status="filled",
            signal_id=signal_id,
            conn=conn,
        )

    for trade in trades:
        repository.create_trade(session_id=session_id, conn=conn, **trade)

    for position in portfolio.positions.values():
        repository.upsert_position(
            session_id=session_id,
            instrument_id=position.instrument_id,
            quantity=position.quantity,
            side=position.side,
            average_entry_price=position.average_entry_price,
            current_price=position.current_price,
            realized_pnl=position.realized_pnl,
            unrealized_pnl=portfolio.position_net_unrealized(position),
            entry_timestamp=position.entry_timestamp,
            entry_fees=position.entry_fees,
            conn=conn,
        )

    snapshot = portfolio.snapshot()
    repository.update_session_portfolio(
        session_id,
        cash=snapshot["cash"],
        realized_pnl=snapshot["realized_pnl"],
        unrealized_pnl=snapshot["unrealized_pnl"],
        equity=snapshot["equity"],
        timestamp=timestamp,
        conn=conn,
    )
    return snapshot
