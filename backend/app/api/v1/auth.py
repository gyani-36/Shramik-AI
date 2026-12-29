from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.responses import build_meta
from app.config import settings
from app.core.auth import Principal, Role, get_current_principal
from app.core.errors import ApiError
from app.core.security import create_access_token
from app.database.session import get_db
from app.models.worker import Worker
from app.schemas.auth import AuthenticatedUser, TokenRequest, TokenResponse
from app.schemas.common import ApiEnvelope
from app.services.authentication import authenticate_demo_user

router = APIRouter(tags=["Authentication"])
DbSession = Annotated[Session, Depends(get_db)]


@router.post(
    "/auth/token",
    response_model=ApiEnvelope[TokenResponse],
    response_model_exclude_none=True,
)
def post_token(
    request: Request,
    body: TokenRequest,
    db: DbSession,
) -> ApiEnvelope[TokenResponse]:
    identity = authenticate_demo_user(
        db,
        username=body.username,
        password=body.password.get_secret_value(),
    )
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    token = create_access_token(
        identity.subject,
        expires_delta=lifetime,
        role=identity.role.value,
        account_id=identity.account_id,
        worker_id=identity.worker_id,
    )
    return ApiEnvelope(
        data=TokenResponse(
            access_token=token,
            expires_in=int(lifetime.total_seconds()),
            user=AuthenticatedUser(
                id=identity.account_id,
                role=identity.role.value,
                worker_id=identity.worker_id,
                language=identity.language,
            ),
        ),
        meta=build_meta(request),
    )


@router.get(
    "/me",
    response_model=ApiEnvelope[AuthenticatedUser],
    response_model_exclude_none=True,
)
def get_me(
    request: Request,
    db: DbSession,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> ApiEnvelope[AuthenticatedUser]:
    language = None
    worker_id = principal.worker_id
    if principal.role == Role.WORKER:
        worker = db.get(Worker, principal.subject)
        if worker is None:
            raise ApiError(404, "NOT_FOUND", "Worker not found.")
        language = worker.language
        worker_id = worker.id

    return ApiEnvelope(
        data=AuthenticatedUser(
            id=principal.account_id,
            role=principal.role.value,
            worker_id=worker_id,
            language=language,
            project_ids=sorted(principal.project_ids) or None,
        ),
        meta=build_meta(request),
    )
