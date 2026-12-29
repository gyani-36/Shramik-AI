from datetime import date, datetime
from typing import Literal

from pydantic import Field, StrictInt, model_validator

from app.schemas.common import ApiSchema, WageStatus


class WageRecordCreate(ApiSchema):
    worker_id: str = Field(min_length=1, max_length=20)
    project_id: str | None = Field(default=None, max_length=80)
    period_start: date
    period_end: date
    days_worked: StrictInt = Field(ge=0)
    gross_amount_paise: StrictInt = Field(ge=0)
    deductions_paise: StrictInt = Field(ge=0)
    net_amount_paise: StrictInt = Field(ge=0)
    amount_paid_paise: StrictInt = Field(ge=0)
    amount_pending_paise: StrictInt = Field(ge=0)
    currency: Literal["INR"] = "INR"

    @model_validator(mode="after")
    def validate_wage_totals(self) -> "WageRecordCreate":
        if self.period_start > self.period_end:
            raise ValueError("periodStart must be on or before periodEnd.")
        period_days = (self.period_end - self.period_start).days + 1
        if self.days_worked > period_days:
            raise ValueError("daysWorked cannot exceed the inclusive payroll period.")
        if self.deductions_paise > self.gross_amount_paise:
            raise ValueError("deductionsPaise cannot exceed grossAmountPaise.")
        if self.net_amount_paise != self.gross_amount_paise - self.deductions_paise:
            raise ValueError("netAmountPaise must equal gross less deductions.")
        if self.amount_paid_paise + self.amount_pending_paise != self.net_amount_paise:
            raise ValueError("Paid and pending amounts must sum to netAmountPaise.")
        return self


class WageRecordRead(ApiSchema):
    id: str
    worker_id: str
    worker: str
    project_id: str | None = None
    project: str | None = None
    period_start: date
    period_end: date
    days_worked: int
    daily_wage: float | None = None
    gross_amount_paise: int
    deductions_paise: int
    net_amount_paise: int
    amount_paid_paise: int
    amount_pending_paise: int
    pending_wage: float
    currency: Literal["INR"]
    status: WageStatus
    paid_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
