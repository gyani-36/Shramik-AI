from datetime import datetime
from enum import Enum
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        from_attributes=True,
        populate_by_name=True,
        extra="forbid",
    )


class WorkerLanguage(str, Enum):
    TELUGU = "te-IN"
    ENGLISH = "en-IN"
    Tenglish = "te-IN-x-tenglish"


class RegistrationStatus(str, Enum):
    PENDING_VERIFICATION = "Pending Verification"
    ACTIVE = "Active"
    REJECTED = "Rejected"
    INACTIVE = "Inactive"


class AttendanceStatus(str, Enum):
    PRESENT = "Present"
    ABSENT = "Absent"
    ON_LEAVE = "On leave"


class WageStatus(str, Enum):
    PENDING = "Pending"
    PARTIALLY_PAID = "Partially Paid"
    PAID = "Paid"
    DISPUTED = "Disputed"


class ComplaintStatus(str, Enum):
    PENDING = "Pending"
    UNDER_REVIEW = "Under Review"
    RESOLVED = "Resolved"


class ComplaintPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    URGENT = "Urgent"


class ComplaintCategory(str, Enum):
    WAGE_DISCREPANCY = "Wage discrepancy"
    DELAYED_SALARY = "Delayed salary"
    WORKPLACE_SAFETY = "Workplace safety"
    HARASSMENT = "Harassment"
    ATTENDANCE_DISCREPANCY = "Attendance discrepancy"


class WageTotals(ApiSchema):
    gross_amount_paise: int
    net_amount_paise: int
    amount_paid_paise: int
    amount_pending_paise: int
    currency: Literal["INR"] = "INR"


class ApiMeta(ApiSchema):
    request_id: str
    timestamp: datetime
    page: int | None = None
    page_size: int | None = None
    total: int | None = None
    has_more: bool | None = None
    totals: WageTotals | None = None


DataT = TypeVar("DataT")


class ApiEnvelope(ApiSchema, Generic[DataT]):
    data: DataT
    meta: ApiMeta


class ApiErrorDetail(ApiSchema):
    field: str
    reason: str


class ApiErrorBody(ApiSchema):
    code: str
    message: str
    details: list[ApiErrorDetail] = Field(default_factory=list)


class ApiErrorEnvelope(ApiSchema):
    error: ApiErrorBody
    meta: ApiMeta
