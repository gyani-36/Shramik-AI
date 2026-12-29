from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.api.responses import build_meta
from app.core.auth import Principal, Role, get_current_principal, require_roles
from app.core.errors import ApiError
from app.database.session import get_db
from app.schemas.common import ApiEnvelope, RegistrationStatus
from app.schemas.worker import WorkerCreate, WorkerRead
from app.services.workers import create_worker, get_worker, list_workers, worker_response

router = APIRouter(prefix="/workers", tags=["Workers"])
DbSession = Annotated[Session, Depends(get_db)]
AdminPrincipal = Annotated[Principal, Depends(require_roles(Role.ADMIN))]


@router.post(
    "",
    response_model=ApiEnvelope[WorkerRead],
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def post_worker(
    request: Request,
    body: WorkerCreate,
    db: DbSession,
    _principal: AdminPrincipal,
) -> ApiEnvelope[WorkerRead]:
    worker = create_worker(db, body)
    return ApiEnvelope(data=worker_response(db, worker), meta=build_meta(request))


@router.get(
    "",
    response_model=ApiEnvelope[list[WorkerRead]],
    response_model_exclude_none=True,
)
def get_workers(
    request: Request,
    db: DbSession,
    principal: Annotated[
        Principal,
        Depends(require_roles(Role.ADMIN, Role.SITE_SUPERVISOR)),
    ],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    project_id: str | None = Query(default=None, alias="projectId", max_length=80),
    registration_status: RegistrationStatus | None = Query(
        default=None,
        alias="registrationStatus",
    ),
) -> ApiEnvelope[list[WorkerRead]]:
    project_ids = None
    if principal.role == Role.SITE_SUPERVISOR:
        if not principal.project_ids:
            raise ApiError(403, "FORBIDDEN", "No project scope is assigned.")
        if project_id and project_id not in principal.project_ids:
            raise ApiError(403, "FORBIDDEN", "The requested project is outside your scope.")
        project_ids = principal.project_ids

    workers, total = list_workers(
        db,
        page=page,
        page_size=page_size,
        search=search,
        project_id=project_id,
        registration_status=registration_status,
        project_ids=project_ids,
    )
    return ApiEnvelope(
        data=workers,
        meta=build_meta(request, page=page, page_size=page_size, total=total),
    )


@router.get(
    "/{workerId}",
    response_model=ApiEnvelope[WorkerRead],
    response_model_exclude_none=True,
)
def get_worker_by_id(
    worker_id: Annotated[str, Path(alias="workerId")],
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> ApiEnvelope[WorkerRead]:
    worker = get_worker(db, worker_id)
    if principal.role == Role.WORKER:
        if principal.subject != worker.id:
            raise ApiError(404, "NOT_FOUND", "Worker not found.")
    elif principal.role == Role.SITE_SUPERVISOR:
        if worker.project_id not in principal.project_ids:
            raise ApiError(404, "NOT_FOUND", "Worker not found.")
    elif principal.role != Role.ADMIN:
        raise ApiError(403, "FORBIDDEN", "You are not allowed to view this worker.")
    return ApiEnvelope(data=worker_response(db, worker), meta=build_meta(request))
