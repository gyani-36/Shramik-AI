from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas.common import (
    ApiSchema,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)


class ComplaintCreate(ApiSchema):
    category: ComplaintCategory
    description: str = Field(min_length=1, max_length=10000)
    evidence_files: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("evidence_files")
    @classmethod
    def evidence_uploads_are_unavailable(cls, value: list[str]) -> list[str]:
        if value:
            raise ValueError("Evidence uploads are not implemented yet.")
        return value


class ComplaintStatusUpdate(ApiSchema):
    status: ComplaintStatus
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class ComplaintStatusHistoryRead(ApiSchema):
    id: str
    previous_status: ComplaintStatus | None = None
    new_status: ComplaintStatus
    actor_id: str
    actor_role: str
    reason: str | None = None
    request_id: str
    created_at: datetime


class ComplaintRead(ApiSchema):
    id: str
    worker_id: str
    worker: str
    category: ComplaintCategory
    description: str
    date: date
    priority: ComplaintPriority
    status: ComplaintStatus
    evidence: bool
    evidence_files: list[str] = Field(default_factory=list)
    analysis: str | None = None
    status_history: list[ComplaintStatusHistoryRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
