from typing import Literal

from pydantic import BaseModel, Field

from modules.execution.costs import DEFAULT_MAKER_FEE_PERCENT, DEFAULT_TAKER_FEE_PERCENT

class SettingsUpdate(BaseModel):
    initialCapital: float = Field(default=10000.0, ge=100.0)
    takerFee: float = Field(default=DEFAULT_TAKER_FEE_PERCENT, ge=0.0)
    makerFee: float = Field(default=DEFAULT_MAKER_FEE_PERCENT, ge=0.0)
    slippage: float = Field(default=0.0, ge=0.0)
    positionSizing: str = Field(default="fixed")
    positionAllocation: float = Field(default=100.0, ge=0.0, le=100.0)
    # Spread used when no live bid/ask is available (backtests).
    # observed = median recorded from the Kraken feed, fixed = `spread` (%).
    spreadMode: Literal["observed", "fixed"] = Field(default="observed")
    spread: float = Field(default=0.0, ge=0.0, le=5.0)