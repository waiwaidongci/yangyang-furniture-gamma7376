from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


RecordId = Annotated[str, Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9._-]+$")]


class RetractionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    donation_id: RecordId
    aliases: list[RecordId] = Field(default_factory=list, max_length=64)
    reason: str = Field(min_length=8, max_length=600)

    @model_validator(mode="after")
    def aliases_differ(self):
        if self.donation_id in self.aliases:
            raise ValueError("Aliases must not repeat the donation ID.")
        return self


class RetractionItem(BaseModel):
    id: UUID
    donation_id: str
    aliases: list[str]
    reason: str
    registered_by: str | None
    registered_at: datetime


class RetractionImpact(BaseModel):
    dataset_ids: list[UUID]
    run_ids: list[UUID]
    matched_record_ids: list[str]


class RetractionResult(RetractionItem):
    created: bool
    affected: RetractionImpact
