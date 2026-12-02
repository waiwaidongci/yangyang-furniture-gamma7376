from typing import Annotated

from fastapi import APIRouter, Depends, Query

from src.cache import write_allowed
from src.enums import Role
from src.errors import Problem
from src.schemas.retractions import RetractionInput, RetractionItem, RetractionResult
from src.security import current_user, require
from src.services import retractions


router = APIRouter(prefix="/retractions", tags=["Retractions"])


@router.post("", response_model=RetractionResult, status_code=201)
def register(data: RetractionInput, user=Depends(require(Role.ANALYST))):
    if not write_allowed(f"retract:{user['id']}", 12):
        raise Problem(429, "retraction_limited", "Retraction quota reached.")
    return retractions.register(data, user["id"])


@router.get("", response_model=list[RetractionItem])
def list_retractions(
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    _user=Depends(current_user),
):
    return retractions.list_retractions(limit, offset)
