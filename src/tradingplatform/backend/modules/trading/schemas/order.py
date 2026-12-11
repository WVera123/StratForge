from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class SessionOrder(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None
    session_id: int
    instrument_id: int
    candle_timestamp: datetime
    side: Literal["buy", "sell"]
    order_type: str = "market"
    quantity: float = Field(gt=0)
    signal: str
    reference_price: float = Field(gt=0)
    fill_price: float = Field(gt=0)
    fee: float = Field(ge=0)
    slippage: float = Field(ge=0)
    status: Literal["filled", "rejected"] = "filled"
    bid: float | None = None
    ask: float | None = None
    price_source: str | None = None
    signal_id: int | None = None
    created_at: datetime | None = None
