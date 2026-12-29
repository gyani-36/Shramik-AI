from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.config import settings

password_hash = PasswordHash.recommended()
_JWT_ALGORITHM = "HS256"


def _signing_key() -> str:
    signing_key = settings.secret_key.get_secret_value()
    if len(signing_key.encode("utf-8")) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 bytes.")
    return signing_key


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
    *,
    role: str | None = None,
    project_ids: list[str] | None = None,
    account_id: str | None = None,
    worker_id: str | None = None,
) -> str:
    signing_key = _signing_key()
    if not subject.strip():
        raise ValueError("Token subject must not be empty.")

    issued_at = datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    if lifetime.total_seconds() <= 0:
        raise ValueError("Access-token lifetime must be positive.")
    claims: dict[str, Any] = {
        "sub": subject,
        "exp": issued_at + lifetime,
        "iat": issued_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "accountId": account_id or subject,
    }
    if role is not None:
        claims["role"] = role
    if worker_id is not None:
        claims["workerId"] = worker_id
    elif role == "worker":
        claims["workerId"] = subject
    if project_ids is not None:
        claims["projectIds"] = project_ids
    return jwt.encode(claims, signing_key, algorithm=_JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        _signing_key(),
        algorithms=[_JWT_ALGORITHM],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["sub", "exp", "iat", "iss", "aud"]},
    )
