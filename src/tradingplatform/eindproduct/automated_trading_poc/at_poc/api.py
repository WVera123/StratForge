import asyncio
import logging
import time
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from api.dependencies.auth import get_current_user_id, require_recent_mfa
from api.routers.AuthRouter import router as auth_router
from at_poc import config
from at_poc.credentials.service import CredentialRejected, CredentialService, KrakenUnreachable
from at_poc.live.engine import LiveSessionRefused, LiveTradingService
from at_poc.notifications import NotificationService
from at_poc.repositories import ApiLogRepository, CredentialRepository, JobRepository
from at_poc.worker import JOB_FEES, JOB_RECONCILE, JOB_VALIDATE_ORDER

logger = logging.getLogger(__name__)
NOTIFICATION_SECONDS = 10

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


class LinkAccountBody(BaseModel):
    api_key: str = Field(min_length=1, max_length=200)
    api_secret: str = Field(min_length=1, max_length=200)


class ValidateOrderBody(BaseModel):
    symbol: str = Field(default="BTC/USD", examples=["BTC/USD"])
    side: Literal["buy", "sell"] = "buy"
    amount_quote: Decimal = Field(gt=0, le=1000, examples=[10])


class RiskLimitsBody(BaseModel):
    # Optional: lower than the defaults, never above the system maximum (6.5.2).
    maxOrderAmount: float | None = Field(default=None, gt=0, le=config.MAX_ORDER_AMOUNT)
    ordersPerHour: int | None = Field(default=None, gt=0, le=config.MAX_ORDERS_PER_HOUR)
    ordersPerDay: int | None = Field(default=None, gt=0, le=config.MAX_ORDERS_PER_DAY)
    dailyLossPct: float | None = Field(default=None, gt=0, le=config.MAX_DAILY_LOSS_PCT)
    sessionLossPct: float | None = Field(default=None, gt=0, le=config.MAX_SESSION_LOSS_PCT)
    maxPriceDeviationPct: float | None = Field(default=None, gt=0, le=config.MAX_PRICE_DEVIATION_PCT)
    maxSpreadPct: float | None = Field(default=None, gt=0, le=config.MAX_SPREAD_PCT)


class StartSessionBody(BaseModel):
    strategy_id: int
    amount: float = Field(gt=0, description="Maximum amount for this session, in the quote currency (USD).")
    confirm_real_money: bool = Field(description="Must be true: this session trades with real money.")
    acknowledge_few_paper_trades: bool = False
    risk_limits: RiskLimitsBody | None = None


class EmergencyStopBody(BaseModel):
    level: Literal[1, 2] = Field(description="1: stop and cancel open orders. 2: also sell the positions.")
    confirm: bool = Field(description="Must be true.")


credential_service = CredentialService(CredentialRepository(), ApiLogRepository())
job_repository = JobRepository()
# The API manages live sessions but never sends an order (ATN-05): it only
# changes the database, the worker acts on it.
live_service = LiveTradingService()
notification_service = NotificationService(live_service.repository)

router = APIRouter(prefix="/live", tags=["Automated Trading PoC"])


def _wait_for_job(job_id: int, user_id: int) -> dict:
    # The worker holds the key, so the API asks it through a job and waits.
    deadline = time.monotonic() + config.JOB_WAIT_SECONDS
    while time.monotonic() < deadline:
        job = job_repository.get(job_id, user_id)
        if job and job["status"] == "done":
            return job["result"]
        if job and job["status"] == "failed":
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail={"job_id": job_id, "error": job["error"]})
        time.sleep(0.25)

    raise HTTPException(
        status.HTTP_504_GATEWAY_TIMEOUT,
        detail={"job_id": job_id, "error": "The worker did not answer in time. Is it running?"},
    )


def _run_job(user_id: int, kind: str, params: dict) -> dict:
    if not credential_service.status(user_id)["linked"]:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="No Kraken account linked.")
    return _wait_for_job(job_repository.create(user_id, kind, params), user_id)


@router.get("/account")
def get_account(user_id: int = Depends(get_current_user_id)):
    return credential_service.status(user_id)


@router.post("/account")
def link_account(body: LinkAccountBody, user_id: int = Depends(require_recent_mfa)):
    # Step-up 2FA: linking a key is an action with real money (AUTH-06).
    try:
        return credential_service.link(user_id, body.api_key, body.api_secret)
    except CredentialRejected as error:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail={"error": error.message, "missing_permissions": error.missing},
        ) from error
    except KrakenUnreachable as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="Kraken could not be reached. Try again.") from error


@router.delete("/account")
def unlink_account(user_id: int = Depends(get_current_user_id)):
    if not credential_service.unlink(user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No Kraken account linked.")
    return {"linked": False, "advice": "Also revoke this key on Kraken (Settings > API)."}


@router.get("/fees")
def get_fees(symbol: str = "BTC/USD", user_id: int = Depends(get_current_user_id)):
    return _run_job(user_id, JOB_FEES, {"symbol": symbol})


@router.post("/orders/validate")
def validate_order(body: ValidateOrderBody, user_id: int = Depends(get_current_user_id)):
    # Phase 3: Kraken checks the order with validate=true; nothing is traded.
    return _run_job(user_id, JOB_VALIDATE_ORDER, {
        "symbol": body.symbol, "side": body.side, "amount_quote": str(body.amount_quote),
    })


@router.post("/sessions")
def start_session(body: StartSessionBody, user_id: int = Depends(require_recent_mfa)):
    # Step-up 2FA: starting a live session is an action with real money (AUTH-06).
    strategy = live_service.strategy_repository.get_strategy_by_id(body.strategy_id)
    if strategy is None or int(live_service._strategy_dict(strategy)["user_id"]) != int(user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Strategy was not found.")

    symbol = live_service.repository.instrument_symbol(int(live_service._strategy_dict(strategy)["crypto1"]))
    # The actual fee tier, fetched by the worker (RISK-18).
    fees = _run_job(user_id, JOB_FEES, {"symbol": symbol})

    try:
        return live_service.create_live_session(
            user_id, body.strategy_id, body.amount, float(fees["taker_fee_pct"]),
            body.confirm_real_money, body.acknowledge_few_paper_trades,
            body.risk_limits.model_dump(exclude_none=True) if body.risk_limits else None,
        )
    except LiveSessionRefused as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail={"code": error.code, "message": error.message, **error.details},
        ) from error


@router.get("/sessions")
def list_sessions(session_status: str | None = None, user_id: int = Depends(get_current_user_id)):
    return live_service.list_sessions(user_id, session_status)


def _session_action(action, session_id: int, user_id: int):
    try:
        return action(session_id, user_id)
    except ValueError as error:
        code = status.HTTP_404_NOT_FOUND if "not found" in str(error).lower() else status.HTTP_409_CONFLICT
        raise HTTPException(code, detail=str(error)) from error


@router.get("/sessions/{session_id}")
def get_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    return _session_action(live_service.get_session_details, session_id, user_id)


@router.post("/sessions/{session_id}/pause")
def pause_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    return _session_action(live_service.pause_session, session_id, user_id)


@router.post("/sessions/{session_id}/resume")
def resume_session(session_id: int, user_id: int = Depends(require_recent_mfa)):
    # RISK-08: only after a reconciliation without differences. The worker
    # runs it, because only the worker can use the key.
    session = _session_action(live_service.get_session, session_id, user_id)
    if session["status"] != "paused":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only paused sessions can be resumed.")

    run = _run_job(user_id, JOB_RECONCILE, {"trigger": "resume"})
    if run["status"] == "failed":
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail={
            "code": "reconciliation_failed", "message": "The comparison with Kraken failed; try again.",
            "error": run.get("error"), "run_id": run["run_id"],
        })
    differences = [d for d in run["differences"] if d.get("session_id") == session_id]
    if differences:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={
            "code": "reconciliation_differences",
            "message": "StratForge and Kraken differed. Kraken's state was taken over; check the session and "
                       "resume again.",
            "differences": differences, "run_id": run["run_id"],
        })
    return _session_action(live_service.resume_session, session_id, user_id)


@router.post("/sessions/{session_id}/stop")
def stop_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    # Sells the session's own position with a real order, then stops.
    return _session_action(live_service.stop_session, session_id, user_id)


@router.get("/limits")
def get_limits(user_id: int = Depends(get_current_user_id)):
    # The system maximums and defaults, for the confirmation screen (6.5.6).
    return {
        "system": {
            "maxSessionAmount": config.MAX_SESSION_AMOUNT, "maxUserAmount": config.MAX_USER_AMOUNT,
            "maxOrderAmount": config.MAX_ORDER_AMOUNT, "ordersPerHour": config.MAX_ORDERS_PER_HOUR,
            "ordersPerDay": config.MAX_ORDERS_PER_DAY, "dailyLossPct": config.MAX_DAILY_LOSS_PCT,
            "sessionLossPct": config.MAX_SESSION_LOSS_PCT, "maxPriceDeviationPct": config.MAX_PRICE_DEVIATION_PCT,
            "maxSpreadPct": config.MAX_SPREAD_PCT,
        },
        "defaults": {"dailyLossPct": config.DEFAULT_DAILY_LOSS_PCT, "sessionLossPct": config.DEFAULT_SESSION_LOSS_PCT},
    }


@router.post("/emergency-stop")
def emergency_stop(body: EmergencyStopBody, user_id: int = Depends(get_current_user_id)):
    # No 2FA: an emergency stop may never be held back, only confirmed (6.5.4).
    if not body.confirm:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Confirm the emergency stop.")
    return live_service.emergency_stop(user_id, body.level)


@router.get("/emergency-stop")
def get_emergency_stop(user_id: int = Depends(get_current_user_id)):
    return live_service.emergency_status(user_id)


@router.delete("/emergency-stop")
def clear_emergency_stop(user_id: int = Depends(require_recent_mfa)):
    # Clearing does need 2FA, like resuming (6.5.3).
    try:
        return live_service.clear_emergency(user_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error)) from error


@router.get("/notifications")
def list_notifications(unread: bool = False, user_id: int = Depends(get_current_user_id)):
    return live_service.repository.list_notifications(user_id, unread_only=unread)


@router.post("/notifications/read")
def read_all_notifications(user_id: int = Depends(get_current_user_id)):
    return {"marked": live_service.repository.mark_notifications_read(user_id)}


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: int, user_id: int = Depends(get_current_user_id)):
    if not live_service.repository.mark_notifications_read(user_id, notification_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unread notification not found.")
    return {"marked": 1}


@router.get("/worker")
def worker_status(user_id: int = Depends(get_current_user_id)):
    # The frontend warns when the worker is down (6.5.4, point 4).
    return notification_service.worker_status()


@router.get("/reconciliations")
def list_reconciliations(user_id: int = Depends(get_current_user_id)):
    return live_service.repository.list_reconciliations(user_id)


@router.post("/reconciliations")
def run_reconciliation(user_id: int = Depends(get_current_user_id)):
    return _run_job(user_id, JOB_RECONCILE, {"trigger": "manual"})


@router.get("/jobs/{job_id}")
def get_job(job_id: int, user_id: int = Depends(get_current_user_id)):
    job = job_repository.get(job_id, user_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job


async def _notifications_loop() -> None:
    # The Notification Service runs in the API (8.2): it watches the worker's
    # heartbeat and reports an outage.
    while True:
        try:
            await asyncio.to_thread(notification_service.run_once)
        except Exception:
            logger.exception("Notification service failed")
        await asyncio.sleep(NOTIFICATION_SECONDS)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(_notifications_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title="StratForge Automated Trading PoC", lifespan=lifespan)

# The backend's login routes, so /docs can be used on its own: log in, pass
# 2FA, then use the access token with "Authorize".
app.include_router(auth_router)
app.include_router(router)


@app.get("/")
def root():
    return {"message": "StratForge Automated Trading PoC API", "live_trading_enabled": config.live_trading_enabled()}
