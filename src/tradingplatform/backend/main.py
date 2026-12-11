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
from api.routers.AuthRouter import router as auth_router
from api.routers.LiveTradingRouter import notifications_loop, router as live_trading_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Crypto Backtesting API...")
    notifications_task = asyncio.create_task(notifications_loop())

    try:
        yield
    finally:
        notifications_task.cancel()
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
app.include_router(auth_router)
app.include_router(live_trading_router)


@app.get("/")
def root():
    return {
        "message": "Crypto Backtesting API is running"
    }