from typing import Literal

from pydantic import Field, SecretStr, field_validator

from app.schemas.common import ApiSchema, WorkerLanguage


class TokenRequest(ApiSchema):
    username: str = Field(min_length=1, max_length=254)
    password: SecretStr

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password", mode="before")
    @classmethod
    def validate_password(cls, value: object) -> object:
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError("Password must contain between 1 and 256 characters.")
        return value


class AuthenticatedUser(ApiSchema):
    id: str
    role: Literal[
        "admin",
        "worker",
        "site_supervisor",
        "claims_reviewer",
        "agent_service",
    ]
    worker_id: str | None = None
    language: WorkerLanguage | None = None
    project_ids: list[str] | None = None


class TokenResponse(ApiSchema):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    user: AuthenticatedUser
