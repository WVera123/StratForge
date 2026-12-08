from fastapi import APIRouter, Depends, HTTPException

from api.dependencies.auth import get_current_user_id

from modules.market_data.services.market_data_service import market_data_service
from modules.market_data.schemas.currency import Currency
from modules.market_data.schemas.market_data import MarketData

# Every route here requires a login, also for data that is not per user.
router = APIRouter(dependencies=[Depends(get_current_user_id)])

@router.get("/currencies", response_model=list[Currency])
def get_currencies():
    return market_data_service.get_currencies()


import logging

logger = logging.getLogger(__name__)


@router.get("/market-data/{crypto}", response_model=list[MarketData])
def get_market_data(crypto: int, timeframe: str):
    try:
        logger.info(
            "Fetching market data: crypto=%s, timeframe=%s",
            crypto,
            timeframe,
        )

        result = market_data_service.get_market_data_one_currency(
            crypto=crypto,
            timeframe=timeframe,
        )

        logger.info(
            "Market data retrieved: %s candles",
            len(result) if result else 0,
        )

        return result or []

    except ValueError as error:
        logger.warning("Market data validation error: %s", error)
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        logger.exception(
            "Unexpected error retrieving market data: crypto=%s, timeframe=%s",
            crypto,
            timeframe,
        )
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while retrieving market data. Check backend logs.",
        )

@router.get("/market-data/{crypto}/range")
def get_market_data_range(crypto: int, timeframe: str):
    try:
        return market_data_service.get_market_data_range(
            crypto=crypto,
            timeframe=timeframe
        )
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error))
