import secrets
from dataclasses import dataclass

from pydantic import SecretStr
from pwdlib.exceptions import UnknownHashError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.auth import Role
from app.core.errors import ApiError
from app.core.security import hash_password, verify_password
from app.models.worker import Worker

_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class DemoIdentity:
    subject: str
    account_id: str
    role: Role
    worker_id: str | None = None
    language: str | None = None


def authenticate_demo_user(
    db: Session,
    *,
    username: str,
    password: str,
) -> DemoIdentity:
    if settings.app_env != "development" or not settings.demo_auth_enabled:
        raise ApiError(
            503,
            "DEPENDENCY_UNAVAILABLE",
            "Demo authentication is disabled.",
        )

    normalized_username = username.strip().casefold()
    is_admin = normalized_username == settings.demo_admin_username.strip().casefold()
    is_worker = normalized_username == settings.demo_worker_username.strip().casefold()
    if is_admin:
        configured_hash = _password_hash_value(settings.demo_admin_password_hash)
    elif is_worker:
        configured_hash = _password_hash_value(settings.demo_worker_password_hash)
    else:
        configured_hash = _DUMMY_PASSWORD_HASH

    if configured_hash is None:
        raise _invalid_auth_configuration()

    try:
        password_matches = verify_password(password, configured_hash)
    except UnknownHashError as error:
        raise _invalid_auth_configuration() from error
    if not password_matches or not (is_admin or is_worker):
        raise _invalid_credentials()

    if is_admin:
        return DemoIdentity(
            subject="demo-admin",
            account_id="demo-admin",
            role=Role.ADMIN,
        )

    worker = db.get(Worker, settings.demo_worker_id.strip())
    if worker is None:
        raise _invalid_credentials()
    return DemoIdentity(
        subject=worker.id,
        account_id=f"demo-worker:{worker.id}",
        role=Role.WORKER,
        worker_id=worker.id,
        language=worker.language,
    )


def _invalid_credentials() -> ApiError:
    return ApiError(401, "UNAUTHORIZED", "Invalid username or password.")


def _password_hash_value(value: SecretStr | str | None) -> str | None:
    if isinstance(value, SecretStr):
        password_hash = value.get_secret_value()
    elif isinstance(value, str):
        password_hash = value
    else:
        return None
    return password_hash if password_hash.strip() else None


def _invalid_auth_configuration() -> ApiError:
    return ApiError(
        503,
        "DEPENDENCY_UNAVAILABLE",
        "Demo authentication configuration is invalid.",
    )
