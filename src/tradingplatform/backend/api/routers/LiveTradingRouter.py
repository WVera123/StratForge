import asyncio
import logging
import time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from api.dependencies.auth import get_current_user_id, require_recent_mfa
from modules.live_trading import config
from modules.live_trading.credentials.service import CredentialRejected, CredentialService, KrakenUnreachable
from modules.live_trading.live import checklist as live_checklist
from modules.live_trading.live.engine import LiveSessionRefused, LiveTradingService
from modules.live_trading.notifications import NotificationService
from modules.live_trading.repositories import ApiLogRepository, CredentialRepository, JobRepository
from modules.live_trading.worker import JOB_FEES, JOB_RECONCILE, JOB_START_INFO, JOB_VALIDATE_ORDER
from modules.trading.services.session_service import paper_trading_service

logger = logging.getLogger(__name__)
NOTIFICATION_SECONDS = 10

logging.getLogger("httpx").setLevel(logging.WARNING)


class LinkAccountBody(BaseModel):
    api_key: str = Field(min_length=1, max_length=200)
    api_secret: str = Field(min_length=1, max_length=200)


class ValidateOrderBody(BaseModel):
    symbol: str = Field(default="BTC/USD", examples=["BTC/USD"])
    side: Literal["buy", "sell"] = "buy"
    amount_quote: Decimal = Field(gt=0, le=1000, examples=[10])


class RiskLimitsBody(BaseModel):
    # Optional: overrides of the defaults. No system maximum (6.5.2).
    maxOrderAmount: float | None = Field(default=None, gt=0)
    ordersPerHour: int | None = Field(default=None, gt=0)
    ordersPerDay: int | None = Field(default=None, gt=0)
    dailyLossPct: float | None = Field(default=None, gt=0, le=100)
    sessionLossPct: float | None = Field(default=None, gt=0, le=100)
    maxPriceDeviationPct: float | None = Field(default=None, gt=0, le=100)
    maxSpreadPct: float | None = Field(default=None, gt=0, le=100)


class StartSessionBody(BaseModel):
    strategy_id: int
    amount: float = Field(gt=0, description="Maximum amount for this session, in the quote currency of the pair (USD or EUR).")
    confirm_real_money: bool = Field(description="Must be true: this session trades with real money.")
    acknowledge_few_paper_trades: bool = False
    # Required for every principle except rule-based: shorts go through Kraken
    # spot margin (research document 6.2.2, AT-12).
    confirm_margin: bool = False
    risk_limits: RiskLimitsBody | None = None
    # Ga live from this paper session (8.7); without it the most recent paper
    # session of the strategy is used for the checklist.
    paper_session_id: int | None = None
    # Checklist items that are not met and that the user confirmed (RISK-16).
    acknowledged_checklist: list[str] = Field(default_factory=list)


class EmergencyStopBody(BaseModel):
    level: Literal[1, 2] = Field(description="1: stop and cancel open orders. 2: also sell the positions.")
    confirm: bool = Field(description="Must be true.")


credential_service = CredentialService(CredentialRepository(), ApiLogRepository())
job_repository = JobRepository()
# The API manages live sessions but never sends an order (ATN-05): it only
# changes the database, the worker acts on it.
live_service = LiveTradingService()
notification_service = NotificationService(live_service.repository)

router = APIRouter(prefix="/live-trading", tags=["Live Trading"])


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
    # Only the worker can use the key. Without a recent heartbeat the job
    # would wait for nothing, so the user is told at once (6.5.5).
    if not notification_service.worker_status()["alive"]:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail={
            "code": "worker_not_running",
            "message": "The live trading worker is not running, so Kraken can not be reached. "
                       "Start it with `python run_live_trading.py` in the backend folder.",
        })
    return _wait_for_job(job_repository.create(user_id, kind, params), user_id)


def _require_same_version() -> None:
    # RISK-27: no live session starts or resumes while the API and the worker
    # run different code (a deployment that reached only one of them).
    worker = notification_service.worker_status()
    if worker["alive"] and not worker["version_match"]:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={
            "code": "version_mismatch",
            "message": "The API and the live trading worker run different versions of StratForge. "
                       "Deploy the same code to both and restart them, then try again.",
            "api_version": worker["api_version"], "worker_version": worker["version"],
        })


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


def _owned_strategy(strategy_id: int, user_id: int) -> dict:
    strategy = live_service.strategy_repository.get_strategy_by_id(strategy_id)
    if strategy is None or int(live_service._strategy_dict(strategy)["user_id"]) != int(user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Strategy was not found.")
    return live_service._strategy_dict(strategy)


def _kraken_account(user_id: int, strategy: dict) -> tuple[float, float | None]:
    # The actual fee tier (RISK-18) and the free quote balance on Kraken,
    # fetched by the worker.
    symbol = live_service.repository.instrument_symbol(int(strategy["crypto1"]))
    result = _run_job(user_id, JOB_START_INFO, {"symbol": symbol})
    available = result.get("available_quote")
    return float(result["taker_fee_pct"]), float(available) if available is not None else None


def _paper_context(user_id: int, strategy_id: int, paper_session_id: int | None) -> tuple[dict | None, float | None]:
    # The paper results and the backtest drawdown for the checklist (6.5.1).
    if paper_session_id is None:
        paper_session_id = live_service.repository.latest_paper_session_id(user_id, strategy_id)
    paper = None
    if paper_session_id is not None:
        try:
            details = paper_trading_service.get_session_details(paper_session_id, user_id)
        except ValueError as error:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Paper session was not found.") from error
        if int(details["session"]["strategy_id"]) != int(strategy_id):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="The paper session runs another strategy.")
        paper = live_checklist.paper_summary(details)
    return paper, live_service.repository.latest_backtest_drawdown(strategy_id)


def _refused(error: LiveSessionRefused) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail={"code": error.code, "message": error.message, **error.details})


@router.get("/start-preview")
def start_preview(strategy_id: int, amount: float, paper_session_id: int | None = None,
                  user_id: int = Depends(get_current_user_id)):
    # The confirmation screen before going live (6.5.6, RISK-14).
    if amount <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="The amount must be above 0.")
    _require_same_version()
    strategy = _owned_strategy(strategy_id, user_id)
    paper, backtest_drawdown = _paper_context(user_id, strategy_id, paper_session_id)
    taker_fee, available = _kraken_account(user_id, strategy)
    try:
        return live_service.start_preview(
            user_id, strategy_id, amount, taker_fee, paper, backtest_drawdown, available,
        )
    except LiveSessionRefused as error:
        raise _refused(error) from error


@router.post("/sessions")
def start_session(body: StartSessionBody, user_id: int = Depends(require_recent_mfa)):
    # Step-up 2FA: starting a live session is an action with real money (AUTH-06).
    _require_same_version()
    strategy = _owned_strategy(body.strategy_id, user_id)
    paper, backtest_drawdown = _paper_context(user_id, body.strategy_id, body.paper_session_id)
    taker_fee, available = _kraken_account(user_id, strategy)

    # RISK-16: every checklist item that is not met is confirmed explicitly.
    round_trips = live_service.repository.count_paper_round_trips(user_id, body.strategy_id)
    checklist = live_checklist.build_checklist(round_trips, paper, backtest_drawdown, body.amount, available)
    missing = live_checklist.unconfirmed(checklist, body.acknowledge_few_paper_trades, body.acknowledged_checklist)
    if missing and missing != [live_checklist.PAPER_TRADES]:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={
            "code": "checklist_unconfirmed",
            "message": "Confirm the checklist items that are not met before going live.",
            "unconfirmed": missing, "checklist": checklist,
        })
    confirmed = [item["key"] for item in checklist if not item["passed"]]

    try:
        return live_service.create_live_session(
            user_id, body.strategy_id, body.amount, taker_fee,
            body.confirm_real_money, body.acknowledge_few_paper_trades,
            body.risk_limits.model_dump(exclude_none=True) if body.risk_limits else None,
            paper_session_id=paper["session_id"] if paper and body.paper_session_id else None,
            confirmed_checklist=[key for key in confirmed if key not in missing],
            confirm_margin=body.confirm_margin,
        )
    except LiveSessionRefused as error:
        raise _refused(error) from error
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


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


@router.get("/sessions/{session_id}/chart")
def get_session_chart(session_id: int, user_id: int = Depends(get_current_user_id)):
    return _session_action(
        lambda sid, uid: live_service.get_session_chart_data(session_id=sid, user_id=uid), session_id, user_id,
    )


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
    _require_same_version()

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
    # The defaults, for the confirmation screen (6.5.6). There are no system
    # maximums; the order amount and order rates depend on the session.
    return {
        "defaults": {
            "dailyLossPct": config.DEFAULT_DAILY_LOSS_PCT, "sessionLossPct": config.DEFAULT_SESSION_LOSS_PCT,
            "maxPriceDeviationPct": config.DEFAULT_PRICE_DEVIATION_PCT, "maxSpreadPct": config.DEFAULT_SPREAD_PCT,
            "ordersPerHour": config.DEFAULT_ORDERS_PER_HOUR, "ordersPerDay": config.DEFAULT_ORDERS_PER_DAY,
            "orderRateFactor": config.ORDER_RATE_FACTOR,
        },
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


async def notifications_loop() -> None:
    # The Notification Service runs in the API (8.2): it watches the worker's
    # heartbeat and reports an outage. Started from the lifespan in main.py.
    while True:
        try:
            await asyncio.to_thread(notification_service.run_once)
        except Exception:
            logger.exception("Notification service failed")
        await asyncio.sleep(NOTIFICATION_SECONDS)
