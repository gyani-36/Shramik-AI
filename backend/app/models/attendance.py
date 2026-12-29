from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin, UTCDateTime


def _attendance_id() -> str:
    return f"ATT-{uuid4().hex[:12].upper()}"


class Attendance(TimestampMixin, Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("worker_id", "date", name="uq_attendance_worker_date"),
        CheckConstraint(
            "status IN ('Present', 'Absent', 'On leave')",
            name="ck_attendance_status",
        ),
        CheckConstraint(
            "source IN ('worker', 'supervisor', 'admin', 'import')",
            name="ck_attendance_source",
        ),
        CheckConstraint(
            "check_in IS NULL OR check_out IS NULL OR check_out >= check_in",
            name="ck_attendance_check_time_order",
        ),
        Index("ix_attendance_date_status", "date", "status"),
        Index("ix_attendance_project_id", "project_id"),
    )

    id: Mapped[str] = mapped_column(
        String(24),
        primary_key=True,
        default=_attendance_id,
    )
    worker_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    project_id: Mapped[str | None] = mapped_column(String(80))
    project: Mapped[str | None] = mapped_column(String(160))
    date: Mapped[date] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    check_in: Mapped[datetime | None] = mapped_column(UTCDateTime())
    check_out: Mapped[datetime | None] = mapped_column(UTCDateTime())
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(String(2000))
    worker: Mapped["Worker"] = relationship(back_populates="attendance_records")
