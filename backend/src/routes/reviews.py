from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from src.enums import Role
from src.schemas.reviews import ReviewInput, ReviewItem
from src.security import current_user, require
from src.services import exports, reviews


router = APIRouter(prefix="/runs/{run_id}", tags=["Review and handoff"])


@router.put("/review", response_model=ReviewItem)
def submit_review(run_id: UUID, data: ReviewInput, user=Depends(require(Role.REVIEWER))):
    return reviews.decide(run_id, user["id"], data)


@router.get("/review", response_model=ReviewItem)
def read_review(run_id: UUID, _user=Depends(current_user)):
    return reviews.read(run_id)


@router.get("/release")
def release(run_id: UUID, _user=Depends(current_user)):
    return exports.publication(run_id)


@router.get("/release.csv", response_class=Response)
def download(run_id: UUID, _user=Depends(current_user)):
    release = exports.publication(run_id)
    return Response(
        exports.render_csv(release), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{release["resource"]}-{run_id}.csv"'},
    )


@router.get("/release/upholstery-station-allocation")
def handoff_plan(
    run_id: UUID,
    capacity: Annotated[int, Query(ge=0, le=500)],
    _user=Depends(current_user),
):
    return exports.allocation(run_id, capacity)
