
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers.StrategyRouter import router as strategy_router
from api.routers.BacktestRouter import router as backtest_router
from api.routers.MarketDataRouter import router as market_data_router
from api.routers.SettingsRouter import router as settings_router
from api.routers.PrincipleRouter import router as principle_router
from api.routers.PaperTradingRouter import router as paper_trading_router

from modules.market_data.services.market_data_service import (
    market_data_service
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    websocket_task = None

    logger.info("Starting Crypto Backtesting API...")

    try:
        # Start Kraken WebSocket client in the background.
        logger.info("Starting Kraken WebSocket client...")

        websocket_task = asyncio.create_task(
            market_data_service.start(),
            name="kraken-websocket-task"
        )

        app.state.websocket_task = websocket_task

        yield

    finally:
        # Stop Kraken WebSocket client during application shutdown.
        logger.info("Stopping Kraken WebSocket client...")

        try:
            await market_data_service.stop()

        except Exception:
            logger.exception("Error stopping Kraken WebSocket client")

        # Make sure the background task is stopped.
        if websocket_task and not websocket_task.done():

            websocket_task.cancel()

            try:
                await websocket_task

            except asyncio.CancelledError:
                logger.info("Kraken WebSocket task cancelled.")

            except Exception:
                logger.exception(
                    "Error while waiting for Kraken WebSocket task"
                )

        logger.info("Crypto Backtesting API stopped.")


app = FastAPI(
    title="Crypto Backtesting API",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8001"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routers.
app.include_router(strategy_router)
app.include_router(backtest_router)
app.include_router(market_data_router)
app.include_router(settings_router)
app.include_router(principle_router)
app.include_router(paper_trading_router)


@app.get("/")
def root():
    return {
        "message": "Crypto Backtesting API is running"
    }