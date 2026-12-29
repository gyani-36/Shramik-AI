from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.api.responses import build_meta
from app.core.auth import Principal, Role, get_current_principal, require_roles
from app.core.errors import ApiError
from app.database.session import get_db
from app.schemas.common import ApiEnvelope, WageStatus
from app.schemas.wage_record import WageRecordCreate, WageRecordRead
from app.services.workers import get_worker
from app.services.wages import (
    create_wage_record,
    get_wage_record,
    list_wage_records,
    wage_record_response,
)

router = APIRouter(tags=["Wages"])
DbSession = Annotated[Session, Depends(get_db)]
AdminPrincipal = Annotated[Principal, Depends(require_roles(Role.ADMIN))]


def _check_period(period_start: date | None, period_end: date | None) -> None:
    if period_start and period_end and period_start > period_end:
        raise ApiError(
            422,
            "VALIDATION_ERROR",
            "periodStart must be on or before periodEnd.",
        )


@router.post(
    "/wages",
    response_model=ApiEnvelope[WageRecordRead],
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def post_wage_record(
    body: WageRecordCreate,
    request: Request,
    db: DbSession,
    _principal: AdminPrincipal,
) -> ApiEnvelope[WageRecordRead]:
    record = create_wage_record(db, body)
    return ApiEnvelope(
        data=wage_record_response(get_wage_record(db, record.id)),
        meta=build_meta(request),
    )


@router.get(
    "/wages",
    response_model=ApiEnvelope[list[WageRecordRead]],
    response_model_exclude_none=True,
)
def get_wage_records(
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=100),
    worker_id: str | None = Query(default=None, alias="workerId", max_length=20),
    project_id: str | None = Query(default=None, alias="projectId", max_length=80),
    period_start: date | None = Query(default=None, alias="periodStart"),
    period_end: date | None = Query(default=None, alias="periodEnd"),
    status_filter: WageStatus | None = Query(default=None, alias="status"),
) -> ApiEnvelope[list[WageRecordRead]]:
    _check_period(period_start, period_end)
    if principal.role == Role.WORKER:
        if worker_id and worker_id != principal.subject:
            raise ApiError(403, "FORBIDDEN", "Workers can only view their own wage records.")
        worker_id = principal.subject
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view wage records.")

    records, total, totals = list_wage_records(
        db,
        page=page,
        page_size=page_size,
        worker_id=worker_id,
        project_id=project_id,
        period_start=period_start,
        period_end=period_end,
        status=status_filter,
    )
    return ApiEnvelope(
        data=records,
        meta=build_meta(
            request,
            page=page,
            page_size=page_size,
            total=total,
            totals=totals,
        ),
    )


@router.get(
    "/workers/{workerId}/wages",
    response_model=ApiEnvelope[list[WageRecordRead]],
    response_model_exclude_none=True,
)
def get_worker_wage_records(
    worker_id: Annotated[str, Path(alias="workerId")],
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=100),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
) -> ApiEnvelope[list[WageRecordRead]]:
    _check_period(from_date, to_date)
    if principal.role == Role.WORKER:
        if principal.subject != worker_id:
            raise ApiError(404, "NOT_FOUND", "Worker not found.")
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view wage records.")
    get_worker(db, worker_id)

    records, total, totals = list_wage_records(
        db,
        page=page,
        page_size=page_size,
        worker_id=worker_id,
        project_id=None,
        period_start=from_date,
        period_end=to_date,
        status=None,
    )
    return ApiEnvelope(
        data=records,
        meta=build_meta(
            request,
            page=page,
            page_size=page_size,
            total=total,
            totals=totals,
        ),
    )
