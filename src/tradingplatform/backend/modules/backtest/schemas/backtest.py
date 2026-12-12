from datetime import date
from pydantic import BaseModel, Field, field_validator

class BacktestRequest(BaseModel):
    strategy_id: int = Field(..., gt=0)
    crypto1: int = Field(..., gt=0)
    crypto2: int | None = Field(default=None, gt=0)
    timeframe: str = Field(..., pattern=r"^(1m|5m|15m|1h|4h|1d)$")
    train_start_date: date
    train_end_date: date
    test_start_date: date
    test_end_date: date
    position_sizing: str = Field(default="fixed")
    position_allocation: float = Field(default=1.0, ge=0.0, le=1.0)
    initial_capital: float = Field(default=10000.0, gt=0)
    fee_rate: float = Field(default=0.0, ge=0.0)
    slippage_rate: float = Field(default=0.0, ge=0.0)

class SlippageSensitivityRequest(BaseModel):
    strategy_id: int = Field(..., gt=0)
    start_date: date
    end_date: date
    # Slippage values to test, in basis points (1 bps = 0.01%).
    slippage_bps: list[float] = Field(
        default_factory=lambda: [0, 5, 10, 25, 50, 100],
        min_length=1,
        max_length=12,
    )
    position_sizing: str = Field(default="fixed", pattern=r"^(fixed|compounding)$")
    position_allocation: float = Field(default=1.0, gt=0.0, le=1.0)
    initial_capital: float = Field(default=10000.0, gt=0)

    @field_validator("slippage_bps")
    @classmethod
    def validate_bps(cls, values):
        if any(value < 0 or value > 1000 for value in values):
            raise ValueError("Slippage values must be between 0 and 1000 bps.")
        return values
