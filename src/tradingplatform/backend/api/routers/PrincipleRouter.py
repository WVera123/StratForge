from fastapi import APIRouter, Depends

from api.dependencies.auth import get_current_user_id

from modules.principle.services.principle_service import PrincipleService
from modules.principle.schemas.principle import Principle

# Every route here requires a login, also for data that is not per user.
router = APIRouter(dependencies=[Depends(get_current_user_id)])
principle_service = PrincipleService()


@router.get("/principles", response_model=list[Principle])
def get_principles():
    return principle_service.get_principles()
