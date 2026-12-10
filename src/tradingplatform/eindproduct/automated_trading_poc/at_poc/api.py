import logging
import time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from api.dependencies.auth import get_current_user_id, require_recent_mfa
from api.routers.AuthRouter import router as auth_router
from at_poc import config
from at_poc.credentials.service import CredentialRejected, CredentialService, KrakenUnreachable
from at_poc.repositories import ApiLogRepository, CredentialRepository, JobRepository
from at_poc.worker import JOB_FEES, JOB_VALIDATE_ORDER

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


class LinkAccountBody(BaseModel):
    api_key: str = Field(min_length=1, max_length=200)
    api_secret: str = Field(min_length=1, max_length=200)


class ValidateOrderBody(BaseModel):
    symbol: str = Field(default="BTC/USD", examples=["BTC/USD"])
    side: Literal["buy", "sell"] = "buy"
    amount_quote: Decimal = Field(gt=0, le=1000, examples=[10])


credential_service = CredentialService(CredentialRepository(), ApiLogRepository())
job_repository = JobRepository()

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


@router.get("/jobs/{job_id}")
def get_job(job_id: int, user_id: int = Depends(get_current_user_id)):
    job = job_repository.get(job_id, user_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job


app = FastAPI(title="StratForge Automated Trading PoC")

# The backend's login routes, so /docs can be used on its own: log in, pass
# 2FA, then use the access token with "Authorize".
app.include_router(auth_router)
app.include_router(router)


@app.get("/")
def root():
    return {"message": "StratForge Automated Trading PoC API", "live_trading_enabled": config.live_trading_enabled()}
