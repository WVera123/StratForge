from fastapi import APIRouter, Depends, HTTPException

from api.dependencies.auth import get_current_user_id

from modules.paper_trading.services.paper_trading_service import paper_trading_service
from modules.paper_trading.schemas.paper_session import PaperSession
from modules.paper_trading.schemas.paper_position import PaperPosition
from modules.paper_trading.schemas.paper_order import PaperOrder
from modules.paper_trading.schemas.paper_trade import PaperTrade
from modules.paper_trading.services.paper_trading_aggregation import build_portfolio_summary

router = APIRouter(prefix="/paper-trading", tags=["Paper Trading"])


def handle_error(error: Exception):
    if isinstance(error, PermissionError):
        raise HTTPException(status_code=403, detail=str(error))

    if isinstance(error, ValueError):
        raise HTTPException(status_code=400, detail=str(error))

    raise HTTPException(status_code=500, detail="An unexpected error occurred.")

@router.get("/sessions/get", response_model=list[PaperSession])
def get_paper_trading_sessions(user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.list_sessions(user_id)
    except Exception as error:
        handle_error(error)
        
@router.get("/portfolio/get")
def get_combined_portfolio(user_id: int = Depends(get_current_user_id)):
    try:
        sessions = paper_trading_service.list_sessions(user_id)
        return build_portfolio_summary(sessions, paper_trading_service.repository)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@router.get("/sessions/get_details/{session_id}")
def get_paper_trading_session_details(
    session_id: int,
    user_id: int = Depends(get_current_user_id)
):
    try:
        return paper_trading_service.get_session_details(
            session_id,
            user_id
        )

    except Exception as error:
        handle_error(error)

@router.get("/sessions/{session_id}/chart")
def get_paper_trading_session_chart(
    session_id: int,
    user_id: int = Depends(get_current_user_id)
):
    try:
        return paper_trading_service.get_session_chart_data(
            session_id=session_id,
            user_id=user_id
        )
    except Exception as error:
        handle_error(error)

@router.get("/sessions/{session_id}/positions", response_model=list[PaperPosition])
def get_positions(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        paper_trading_service.get_session(session_id, user_id)
        return paper_trading_service.repository.get_positions(session_id)
    except Exception as error:
        handle_error(error)


@router.get("/sessions/{session_id}/trades", response_model=list[PaperTrade])
def get_trades(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        paper_trading_service.get_session(session_id, user_id)
        return paper_trading_service.repository.list_trades(session_id)
    except Exception as error:
        handle_error(error)


@router.get("/sessions/{session_id}/orders", response_model=list[PaperOrder])
def get_orders(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        paper_trading_service.get_session(session_id, user_id)
        return paper_trading_service.repository.list_orders(session_id)
    except Exception as error:
        handle_error(error)


@router.post("/sessions/start")
def start_paper_trading_session(strategy_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.create_session(user_id, strategy_id)
    except Exception as error:
        handle_error(error)


@router.post("/sessions/{session_id}/pause")
def pause_paper_trading_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.pause_session(session_id, user_id)
    except Exception as error:
        handle_error(error)


@router.post("/sessions/{session_id}/resume")
def resume_paper_trading_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.resume_session(session_id, user_id)
    except Exception as error:
        handle_error(error)


@router.post("/sessions/{session_id}/rerun")
def rerun_paper_trading_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.rerun_session(session_id, user_id)
    except Exception as error:
        handle_error(error)


@router.post("/sessions/{session_id}/stop")
def stop_paper_trading_session(session_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return paper_trading_service.stop_session(session_id, user_id)
    except Exception as error:
        handle_error(error)
        