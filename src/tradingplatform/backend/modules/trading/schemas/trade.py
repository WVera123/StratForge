from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class SessionTrade(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None
    session_id: int
    instrument_id: int
    side: Literal["long", "short"]
    quantity: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    exit_price: float = Field(gt=0)
    entry_timestamp: datetime
    exit_timestamp: datetime
    gross_pnl: float
    fees: float = 0
    net_pnl: float
    exit_reason: str | None = None
    created_at: datetime | None = None
