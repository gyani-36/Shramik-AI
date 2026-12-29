import hashlib
import json
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.auth import Principal
from app.core.errors import ApiError
from app.models.complaint import Complaint, ComplaintStatusHistory
from app.models.worker import Worker
from app.schemas.common import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)
from app.schemas.complaint import (
    ComplaintCreate,
    ComplaintRead,
    ComplaintStatusHistoryRead,
    ComplaintStatusUpdate,
)

_VALID_TRANSITIONS = {
    ComplaintStatus.PENDING: {ComplaintStatus.UNDER_REVIEW},
    ComplaintStatus.UNDER_REVIEW: {ComplaintStatus.RESOLVED},
    ComplaintStatus.RESOLVED: set(),
}


def create_complaint(
    db: Session,
    request: ComplaintCreate,
    principal: Principal,
    request_id: str,
    idempotency_key: str,
) -> ComplaintRead:
    worker = db.get(Worker, principal.subject)
    if worker is None:
        raise ApiError(404, "NOT_FOUND", "Worker not found.")

    fingerprint = _request_fingerprint(request)
    existing = _find_idempotent_complaint(db, worker.id, idempotency_key)
    if existing is not None:
        if existing.request_fingerprint != fingerprint:
            raise ApiError(
                409,
                "IDEMPOTENCY_CONFLICT",
                "This Idempotency-Key was already used with a different request.",
            )
        return _complaint_response(existing)

    complaint = Complaint(
        worker_id=worker.id,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        category=request.category.value,
        description=request.description,
        date=datetime.now(timezone.utc).date(),
        priority=ComplaintPriority.MEDIUM.value,
        status=ComplaintStatus.PENDING.value,
        evidence=False,
        analysis=None,
    )
    complaint.status_history.append(
        ComplaintStatusHistory(
            previous_status=None,
            new_status=ComplaintStatus.PENDING.value,
            actor_id=principal.subject,
            actor_role=principal.role.value,
            reason=None,
            request_id=request_id,
        )
    )
    db.add(complaint)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        existing = _find_idempotent_complaint(db, worker.id, idempotency_key)
        if existing is not None and existing.request_fingerprint == fingerprint:
            return _complaint_response(existing)
        raise ApiError(
            409,
            "IDEMPOTENCY_CONFLICT",
            "This Idempotency-Key conflicts with an existing complaint.",
        ) from error
    db.refresh(complaint)
    return _complaint_response(complaint)


def get_complaint(db: Session, complaint_id: str) -> ComplaintRead:
    complaint = _load_complaint(db, complaint_id)
    return _complaint_response(complaint)


def list_complaints(
    db: Session,
    *,
    page: int,
    page_size: int,
    worker_id: str | None,
    status: ComplaintStatus | None,
    category: ComplaintCategory | None,
    priority: ComplaintPriority | None,
    project_id: str | None,
    from_date: date | None,
    to_date: date | None,
) -> tuple[list[ComplaintRead], int]:
    filters = []
    if worker_id:
        filters.append(Complaint.worker_id == worker_id)
    if status:
        filters.append(Complaint.status == status.value)
    if category:
        filters.append(Complaint.category == category.value)
    if priority:
        filters.append(Complaint.priority == priority.value)
    if project_id:
        filters.append(Worker.project_id == project_id)
    if from_date:
        filters.append(Complaint.date >= from_date)
    if to_date:
        filters.append(Complaint.date <= to_date)

    query = select(Complaint).join(Worker).where(*filters)
    total = db.scalar(
        select(func.count()).select_from(Complaint).join(Worker).where(*filters)
    ) or 0
    complaints = db.scalars(
        query.options(
            joinedload(Complaint.worker),
            selectinload(Complaint.status_history),
        )
        .order_by(Complaint.created_at.desc(), Complaint.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).unique().all()
    return [_complaint_response(complaint) for complaint in complaints], total


def update_complaint_status(
    db: Session,
    complaint_id: str,
    request: ComplaintStatusUpdate,
    principal: Principal,
    request_id: str,
) -> ComplaintRead:
    complaint = _load_complaint(db, complaint_id)
    current_status = ComplaintStatus(complaint.status)
    if request.status not in _VALID_TRANSITIONS[current_status]:
        raise ApiError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"Cannot change complaint status from {current_status.value} "
            f"to {request.status.value}.",
        )

    complaint.status = request.status.value
    event = ComplaintStatusHistory(
        complaint_id=complaint.id,
        previous_status=current_status.value,
        new_status=request.status.value,
        actor_id=principal.subject,
        actor_role=principal.role.value,
        reason=request.reason,
        request_id=request_id,
    )
    db.add(event)
    db.commit()
    return _complaint_response(_load_complaint(db, complaint_id))


def _load_complaint(db: Session, complaint_id: str) -> Complaint:
    complaint = db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.worker),
            selectinload(Complaint.status_history),
        )
        .where(Complaint.id == complaint_id)
    )
    if complaint is None:
        raise ApiError(404, "NOT_FOUND", "Complaint not found.")
    return complaint


def _find_idempotent_complaint(
    db: Session,
    worker_id: str,
    idempotency_key: str,
) -> Complaint | None:
    return db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.worker),
            selectinload(Complaint.status_history),
        )
        .where(
            Complaint.worker_id == worker_id,
            Complaint.idempotency_key == idempotency_key,
        )
    )


def _request_fingerprint(request: ComplaintCreate) -> str:
    canonical_request = json.dumps(
        {
            "category": request.category.value,
            "description": request.description,
            "evidenceFiles": request.evidence_files,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()


def _complaint_response(complaint: Complaint) -> ComplaintRead:
    return ComplaintRead(
        id=complaint.id,
        worker_id=complaint.worker_id,
        worker=complaint.worker.name,
        category=complaint.category,
        description=complaint.description,
        date=complaint.date,
        priority=complaint.priority,
        status=complaint.status,
        evidence=complaint.evidence,
        evidence_files=[],
        analysis=complaint.analysis,
        status_history=[
            ComplaintStatusHistoryRead(
                id=event.id,
                previous_status=event.previous_status,
                new_status=event.new_status,
                actor_id=event.actor_id,
                actor_role=event.actor_role,
                reason=event.reason,
                request_id=event.request_id,
                created_at=event.created_at,
            )
            for event in complaint.status_history
        ],
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )
