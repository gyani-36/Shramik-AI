from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas.common import ApiSchema, RegistrationStatus, WorkerLanguage


class WorkerCreate(ApiSchema):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(pattern=r"^\+[1-9]\d{1,14}$", max_length=16)
    project: str | None = Field(default=None, max_length=160)
    project_id: str | None = Field(default=None, max_length=80)
    role: str | None = Field(default=None, max_length=120)
    employment_type: str | None = Field(default=None, max_length=120)
    joined: date | None = None
    language: WorkerLanguage = WorkerLanguage.TELUGU

    @field_validator("name", "phone", "project", "project_id", "role", "employment_type", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("name")
    @classmethod
    def require_name(cls, value: str) -> str:
        if not value:
            raise ValueError("Name must contain non-whitespace characters.")
        return value


class WorkerRead(ApiSchema):
    id: str
    name: str
    phone: str
    project: str | None = None
    project_id: str | None = None
    role: str | None = None
    employment_type: str | None = None
    joined: date | None = None
    language: WorkerLanguage
    attendance: str | None = None
    daily_wage: float | None = None
    pending_wage: float = 0
    registration_status: RegistrationStatus
    created_at: datetime
    updated_at: datetime
