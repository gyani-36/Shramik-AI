from dataclasses import dataclass
from enum import Enum
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import ApiError
from app.core.security import decode_access_token


class Role(str, Enum):
    WORKER = "worker"
    SITE_SUPERVISOR = "site_supervisor"
    ADMIN = "admin"
    CLAIMS_REVIEWER = "claims_reviewer"
    AGENT_SERVICE = "agent_service"


@dataclass(frozen=True)
class Principal:
    subject: str
    role: Role
    project_ids: frozenset[str]
    account_id: str
    worker_id: str | None


_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer_scheme),
    ],
) -> Principal:
    if credentials is None:
        raise ApiError(
            401,
            "AUTHENTICATION_REQUIRED",
            "A valid bearer token is required.",
        )

    try:
        claims = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, RuntimeError) as error:
        raise ApiError(
            401,
            "AUTHENTICATION_REQUIRED",
            "The bearer token is invalid or expired.",
        ) from error

    subject = claims.get("sub")
    try:
        role = Role(claims.get("role"))
    except (TypeError, ValueError) as error:
        raise ApiError(
            401,
            "AUTHENTICATION_REQUIRED",
            "The bearer token does not contain a valid role.",
        ) from error

    project_ids = claims.get("projectIds", [])
    account_id = claims.get("accountId", subject)
    worker_id = claims.get("workerId")
    if (
        not isinstance(subject, str)
        or not subject.strip()
        or not isinstance(account_id, str)
        or not account_id.strip()
        or not isinstance(project_ids, list)
        or any(not isinstance(project_id, str) for project_id in project_ids)
        or (worker_id is not None and not isinstance(worker_id, str))
        or (role == Role.WORKER and worker_id not in {None, subject})
        or (role != Role.WORKER and worker_id is not None)
    ):
        raise ApiError(
            401,
            "AUTHENTICATION_REQUIRED",
            "The bearer token claims are invalid.",
        )

    return Principal(
        subject=subject,
        role=role,
        project_ids=frozenset(project_ids),
        account_id=account_id,
        worker_id=worker_id or (subject if role == Role.WORKER else None),
    )


def require_roles(*roles: Role) -> Callable[..., Principal]:
    def verify_role(
        principal: Annotated[Principal, Depends(get_current_principal)],
    ) -> Principal:
        if principal.role not in roles:
            raise ApiError(403, "FORBIDDEN", "You are not allowed to perform this action.")
        return principal

    return verify_role
