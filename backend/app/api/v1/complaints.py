from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.api.responses import build_meta
from app.core.auth import Principal, Role, get_current_principal, require_roles
from app.core.errors import ApiError
from app.database.session import get_db
from app.schemas.complaint import ComplaintCreate, ComplaintRead, ComplaintStatusUpdate
from app.schemas.common import (
    ApiEnvelope,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)
from app.services.complaints import (
    create_complaint,
    get_complaint,
    list_complaints,
    update_complaint_status,
)

router = APIRouter(prefix="/complaints", tags=["Complaints"])
DbSession = Annotated[Session, Depends(get_db)]


@router.post(
    "",
    response_model=ApiEnvelope[ComplaintRead],
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def post_complaint(
    body: ComplaintCreate,
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_roles(Role.WORKER))],
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=1,
            max_length=128,
            pattern=r"^[A-Za-z0-9._:-]+$",
        ),
    ],
) -> ApiEnvelope[ComplaintRead]:
    meta = build_meta(request)
    complaint = create_complaint(
        db,
        body,
        principal,
        meta.request_id,
        idempotency_key,
    )
    return ApiEnvelope(data=complaint, meta=meta)


@router.get(
    "",
    response_model=ApiEnvelope[list[ComplaintRead]],
    response_model_exclude_none=True,
)
def get_complaints(
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=100),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    category: ComplaintCategory | None = None,
    priority: ComplaintPriority | None = None,
    project_id: str | None = Query(default=None, alias="projectId", max_length=80),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
) -> ApiEnvelope[list[ComplaintRead]]:
    if from_date and to_date and from_date > to_date:
        raise ApiError(422, "VALIDATION_ERROR", "from must be on or before to.")

    worker_id = None
    if principal.role == Role.WORKER:
        worker_id = principal.subject
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view complaints.")

    complaints, total = list_complaints(
        db,
        page=page,
        page_size=page_size,
        worker_id=worker_id,
        status=status_filter,
        category=category,
        priority=priority,
        project_id=project_id,
        from_date=from_date,
        to_date=to_date,
    )
    return ApiEnvelope(
        data=complaints,
        meta=build_meta(request, page=page, page_size=page_size, total=total),
    )


@router.get(
    "/{complaintId}",
    response_model=ApiEnvelope[ComplaintRead],
    response_model_exclude_none=True,
)
def get_complaint_by_id(
    complaint_id: Annotated[str, Path(alias="complaintId")],
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> ApiEnvelope[ComplaintRead]:
    complaint = get_complaint(db, complaint_id)
    if principal.role == Role.WORKER:
        if complaint.worker_id != principal.subject:
            raise ApiError(404, "NOT_FOUND", "Complaint not found.")
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view this complaint.")
    return ApiEnvelope(data=complaint, meta=build_meta(request))


@router.patch(
    "/{complaintId}/status",
    response_model=ApiEnvelope[ComplaintRead],
    response_model_exclude_none=True,
)
def patch_complaint_status(
    complaint_id: Annotated[str, Path(alias="complaintId")],
    body: ComplaintStatusUpdate,
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_roles(Role.ADMIN))],
) -> ApiEnvelope[ComplaintRead]:
    meta = build_meta(request)
    complaint = update_complaint_status(
        db,
        complaint_id,
        body,
        principal,
        meta.request_id,
    )
    return ApiEnvelope(data=complaint, meta=meta)
