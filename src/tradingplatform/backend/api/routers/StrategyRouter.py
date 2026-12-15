from fastapi import APIRouter, Depends, HTTPException

from api.dependencies.auth import get_current_user_id
from modules.strategy.services.strategy_service import StrategyInUseError, StrategyService
from modules.strategy.schemas.strategy import Strategy, StrategyCreate

# Every route here requires a login, also for data that is not per user.
router = APIRouter(dependencies=[Depends(get_current_user_id)])
strategy_service = StrategyService()


@router.get("/strategies/get")
def get_strategies(user_id: int = Depends(get_current_user_id)):
    try:
        return strategy_service.get_strategies(user_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/strategies/{strategy_id}")
def get_strategy(strategy_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return strategy_service.get_strategy(strategy_id, user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/strategies/delete-check/{strategy_id}")
def check_delete_strategy(strategy_id: int, user_id: int = Depends(get_current_user_id)):
    # Lets the page say why a strategy cannot be deleted before asking to confirm.
    try:
        reason = strategy_service.get_delete_blocker(strategy_id, user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"deletable": reason is None, "reason": reason}


@router.post("/strategies/delete/{strategy_id}")
def delete_strategy(strategy_id: int, user_id: int = Depends(get_current_user_id)):
    try:
        return strategy_service.delete_strategy(strategy_id, user_id)
    except StrategyInUseError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


@router.post("/strategies/edit/{strategy_id}", response_model=Strategy)
def edit_strategy(strategy_id: int, strategy: StrategyCreate, user_id: int = Depends(get_current_user_id)):
    try:
        return strategy_service.edit_strategy(strategy_id=strategy_id, strategy=strategy, user_id=user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

@router.get("/strategies/{principle}/parameters")
def get_strategy_parameters(principle: str):
    try:
        return strategy_service.get_parameters(principle)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/strategies/create", response_model=Strategy)
def create_strategy(strategy: StrategyCreate, user_id: int = Depends(get_current_user_id)):
    try:
        return strategy_service.create_strategy(strategy, user_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/strategies/{principle}/parameter-groups")
def get_strategy_parameter_groups(principle: str):
    try:
        return strategy_service.get_feature_groups(principle)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
