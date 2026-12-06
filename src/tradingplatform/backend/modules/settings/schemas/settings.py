from typing import Literal

from pydantic import BaseModel, Field

class SettingsUpdate(BaseModel):
    initialCapital: float = Field(default=10000.0, ge=100.0)
    takerFee: float = Field(default=0.0, ge=0.0)
    makerFee: float = Field(default=0.0, ge=0.0)
    slippage: float = Field(default=0.0, ge=0.0)
    positionSizing: str = Field(default="fixed")
    positionAllocation: float = Field(default=100.0, ge=0.0, le=100.0)
    # Spread used when no live bid/ask is available (backtests).
    # observed = median recorded from the Kraken feed, fixed = `spread` (%).
    spreadMode: Literal["observed", "fixed"] = Field(default="observed")
    spread: float = Field(default=0.0, ge=0.0, le=5.0)