from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin, UTCDateTime, utc_now


def _complaint_id() -> str:
    return f"CMP-{utc_now():%Y%m%d}-{uuid4().hex[:6].upper()}"


def _audit_id() -> str:
    return f"AUD-{uuid4().hex[:12].upper()}"


class Complaint(TimestampMixin, Base):
    __tablename__ = "complaints"
    __table_args__ = (
        UniqueConstraint(
            "worker_id",
            "idempotency_key",
            name="uq_complaints_worker_idempotency_key",
        ),
        CheckConstraint(
            "status IN ('Pending', 'Under Review', 'Resolved')",
            name="ck_complaints_status",
        ),
        CheckConstraint(
            "priority IN ('Low', 'Medium', 'High', 'Urgent')",
            name="ck_complaints_priority",
        ),
        Index("ix_complaints_worker_created", "worker_id", "created_at"),
        Index("ix_complaints_status_category", "status", "category"),
    )

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=_complaint_id,
    )
    worker_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    request_fingerprint: Mapped[str | None] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(10000), nullable=False)
    date: Mapped[date] = mapped_column(nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False, default="Medium")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="Pending")
    evidence: Mapped[bool] = mapped_column(nullable=False, default=False)
    analysis: Mapped[str | None] = mapped_column(String(4000))
    worker: Mapped["Worker"] = relationship(back_populates="complaints")
    status_history: Mapped[list["ComplaintStatusHistory"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintStatusHistory.created_at",
    )


class ComplaintStatusHistory(Base):
    __tablename__ = "complaint_status_history"
    __table_args__ = (
        Index(
            "ix_complaint_status_history_complaint_created",
            "complaint_id",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(24),
        primary_key=True,
        default=_audit_id,
    )
    complaint_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(16))
    new_status: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(1000))
    request_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    complaint: Mapped[Complaint] = relationship(back_populates="status_history")
