from __future__ import annotations

from datetime import date
from uuid import uuid4

from sqlalchemy import CheckConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


def _worker_id() -> str:
    return f"SHR-{uuid4().hex[:8].upper()}"


class Worker(TimestampMixin, Base):
    __tablename__ = "workers"
    __table_args__ = (
        CheckConstraint(
            "registration_status IN "
            "('Pending Verification', 'Active', 'Rejected', 'Inactive')",
            name="ck_worker_registration_status",
        ),
        Index("ix_workers_name", "name"),
        Index("ix_workers_project_id", "project_id"),
    )

    id: Mapped[str] = mapped_column(String(20), primary_key=True, default=_worker_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(16), nullable=False, unique=True)
    project: Mapped[str | None] = mapped_column(String(160))
    project_id: Mapped[str | None] = mapped_column(String(80))
    role: Mapped[str | None] = mapped_column(String(120))
    employment_type: Mapped[str | None] = mapped_column(String(120))
    joined: Mapped[date | None] = mapped_column()
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="te-IN")
    registration_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="Pending Verification",
    )
    attendance_records: Mapped[list["Attendance"]] = relationship(
        back_populates="worker",
        passive_deletes=True,
    )
    wage_records: Mapped[list["WageRecord"]] = relationship(
        back_populates="worker",
        passive_deletes=True,
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="worker",
        passive_deletes=True,
    )
