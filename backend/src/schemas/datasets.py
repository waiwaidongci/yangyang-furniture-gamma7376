from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.domain.contract import Observation
from src.enums import RunState
from src.schemas.reviews import ReviewItem


class DatasetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=3, max_length=120, pattern=r"^[^/\\]+$")
    rows: list[Observation] = Field(min_length=1, max_length=5000)


class DatasetItem(BaseModel):
    id: UUID
    name: str
    checksum: str
    row_count: int
    created_at: datetime


class DatasetDetail(DatasetItem):
    preview: list[dict[str, Any]]


class BatchRetraction(BaseModel):
    id: UUID
    donation_id: str
    aliases: list[str]
    reason: str
    registered_by: str | None
    registered_at: datetime
    matched_record_ids: list[str]
    applied_in_latest_run: bool


class BatchHandoffRun(BaseModel):
    id: UUID
    state: RunState
    created_at: datetime
    finished_at: datetime | None
    metrics: dict[str, Any] | None
    handoff: dict[str, Any] | None
    retraction: dict[str, Any] | None
    superseded: bool
    publishable: bool
    review: ReviewItem | None


class BatchHandoff(BaseModel):
    dataset_id: UUID
    name: str
    status: str
    retractions: list[BatchRetraction]
    run: BatchHandoffRun | None
