from datetime import date, datetime

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.schemas.common import ApiSchema, AttendanceStatus


class AttendanceCreate(ApiSchema):
    worker_id: str = Field(min_length=1, max_length=20)
    project_id: str | None = Field(default=None, max_length=80)
    date: date
    status: AttendanceStatus
    check_in: AwareDatetime | None = None
    check_out: AwareDatetime | None = None
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("worker_id", "project_id", "note", mode="before")
    @classmethod
    def trim_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(mode="after")
    def validate_check_times(self) -> "AttendanceCreate":
        if self.check_in and self.check_out and self.check_out < self.check_in:
            raise ValueError("checkOut must be later than or equal to checkIn.")
        return self


class AttendanceRead(ApiSchema):
    id: str
    worker_id: str
    worker: str
    project_id: str | None = None
    project: str | None = None
    date: date
    status: AttendanceStatus
    check_in: datetime | None = None
    check_out: datetime | None = None
    source: str
    note: str | None = None
    created_at: datetime
    updated_at: datetime
