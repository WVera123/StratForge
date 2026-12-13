from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class TradingSessionCreate(BaseModel):
    strategy_id: int = Field(gt=0)


class TradingSession(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    strategy_id: int
    status: Literal["running", "paused", "stopped"]
    timeframe: Literal["1m", "5m", "15m", "1h", "4h", "1d"]
    instrument_id: int
    instrument2_id: int | None = None
    principle: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    settings: dict[str, Any] = Field(default_factory=dict)
    initial_capital: float
    cash: float
    realized_pnl: float = 0
    unrealized_pnl: float = 0
    equity: float
    started_at: datetime | None = None
    paused_at: datetime | None = None
    stopped_at: datetime | None = None
    last_processed_at: datetime | None = None
    parent_session_id: int | None = None
    shadow_of_session_id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TradingSessionSummary(BaseModel):
    session: TradingSession
    positions: list[dict[str, Any]] = Field(default_factory=list)
    open_orders: list[dict[str, Any]] = Field(default_factory=list)
    recent_trades: list[dict[str, Any]] = Field(default_factory=list)
