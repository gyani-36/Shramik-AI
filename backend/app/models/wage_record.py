from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin, UTCDateTime


def _wage_record_id() -> str:
    return f"WAG-{uuid4().hex[:12].upper()}"


class WageRecord(TimestampMixin, Base):
    __tablename__ = "wage_records"
    __table_args__ = (
        CheckConstraint("days_worked >= 0", name="ck_wages_days_worked"),
        CheckConstraint(
            "gross_amount_paise >= 0 AND deductions_paise >= 0 "
            "AND net_amount_paise >= 0 AND amount_paid_paise >= 0 "
            "AND amount_pending_paise >= 0",
            name="ck_wages_nonnegative_amounts",
        ),
        CheckConstraint(
            "net_amount_paise = gross_amount_paise - deductions_paise",
            name="ck_wages_net_amount",
        ),
        CheckConstraint(
            "amount_paid_paise + amount_pending_paise = net_amount_paise",
            name="ck_wages_paid_pending_total",
        ),
        CheckConstraint(
            "status IN ('Pending', 'Partially Paid', 'Paid', 'Disputed')",
            name="ck_wages_status",
        ),
        CheckConstraint("currency = 'INR'", name="ck_wages_currency"),
        Index("ix_wages_worker_period", "worker_id", "period_start", "period_end"),
        Index("ix_wages_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(24),
        primary_key=True,
        default=_wage_record_id,
    )
    worker_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    project_id: Mapped[str | None] = mapped_column(String(80))
    project: Mapped[str | None] = mapped_column(String(160))
    period_start: Mapped[date] = mapped_column(nullable=False)
    period_end: Mapped[date] = mapped_column(nullable=False)
    days_worked: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    deductions_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    net_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    amount_paid_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    amount_pending_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    worker: Mapped["Worker"] = relationship(back_populates="wage_records")
