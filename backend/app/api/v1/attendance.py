from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.responses import build_meta
from app.core.auth import Principal, Role, get_current_principal, require_roles
from app.core.errors import ApiError
from app.database.session import get_db
from app.models.attendance import Attendance
from app.schemas.attendance import AttendanceCreate, AttendanceRead
from app.schemas.common import ApiEnvelope, AttendanceStatus
from app.services.attendance import create_attendance, list_attendance

router = APIRouter(prefix="/attendance", tags=["Attendance"])
DbSession = Annotated[Session, Depends(get_db)]


def _read(record: Attendance) -> AttendanceRead:
    return AttendanceRead(
        id=record.id,
        worker_id=record.worker_id,
        worker=record.worker.name,
        project_id=record.project_id,
        project=record.project,
        date=record.date,
        status=record.status,
        check_in=record.check_in,
        check_out=record.check_out,
        source=record.source,
        note=record.note,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.post(
    "",
    response_model=ApiEnvelope[AttendanceRead],
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def post_attendance(
    body: AttendanceCreate,
    request: Request,
    db: DbSession,
    principal: Annotated[
        Principal,
        Depends(require_roles(Role.ADMIN, Role.SITE_SUPERVISOR)),
    ],
) -> ApiEnvelope[AttendanceRead]:
    record = create_attendance(db, body, principal)
    return ApiEnvelope(data=_read(record), meta=build_meta(request))


@router.get(
    "",
    response_model=ApiEnvelope[list[AttendanceRead]],
    response_model_exclude_none=True,
)
def get_attendance_records(
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=100),
    worker_id: str | None = Query(default=None, alias="workerId", max_length=20),
    project_id: str | None = Query(default=None, alias="projectId", max_length=80),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    status_filter: AttendanceStatus | None = Query(default=None, alias="status"),
) -> ApiEnvelope[list[AttendanceRead]]:
    if from_date and to_date and from_date > to_date:
        raise ApiError(422, "VALIDATION_ERROR", "from must be on or before to.")

    project_ids = None
    if principal.role == Role.WORKER:
        if worker_id and worker_id != principal.subject:
            raise ApiError(403, "FORBIDDEN", "Workers can only view their own attendance.")
        worker_id = principal.subject
    elif principal.role == Role.SITE_SUPERVISOR:
        if not principal.project_ids:
            raise ApiError(403, "FORBIDDEN", "No project scope is assigned.")
        if project_id and project_id not in principal.project_ids:
            raise ApiError(403, "FORBIDDEN", "The requested project is outside your scope.")
        project_ids = principal.project_ids
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view attendance.")

    records, total = list_attendance(
        db,
        page=page,
        page_size=page_size,
        worker_id=worker_id,
        project_id=project_id,
        from_date=from_date,
        to_date=to_date,
        status=status_filter,
        project_ids=project_ids,
    )
    return ApiEnvelope(
        data=[_read(record) for record in records],
        meta=build_meta(request, page=page, page_size=page_size, total=total),
    )
