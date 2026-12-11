from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict


class SessionPosition(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None
    session_id: int
    instrument_id: int
    quantity: float
    side: Literal["long", "short", "flat"]
    average_entry_price: float
    current_price: float
    realized_pnl: float = 0
    unrealized_pnl: float = 0
    entry_timestamp: datetime | None = None
    entry_fees: float = 0
    updated_at: datetime | None = None
