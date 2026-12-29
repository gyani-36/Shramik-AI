from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: Literal["development", "test", "staging", "production"] = "production"
    gemini_api_key: str = ""
    database_url: str = "sqlite:///./shramik_ai.db"
    secret_key: SecretStr = SecretStr("")
    access_token_expire_minutes: int = Field(default=60, gt=0)
    jwt_issuer: str = "shramik-ai-api"
    jwt_audience: str = "shramik-ai-dashboards"
    demo_auth_enabled: bool = False
    demo_admin_username: str = ""
    demo_admin_password_hash: SecretStr = SecretStr("")
    demo_worker_username: str = ""
    demo_worker_password_hash: SecretStr = SecretStr("")
    demo_worker_id: str = ""
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @model_validator(mode="after")
    def validate_demo_auth_configuration(self) -> "Settings":
        if not self.demo_auth_enabled:
            return self
        if self.app_env != "development":
            raise ValueError("DEMO_AUTH_ENABLED can only be used in development.")

        admin_username = self.demo_admin_username.strip()
        worker_username = self.demo_worker_username.strip()
        admin_hash = self.demo_admin_password_hash.get_secret_value()
        worker_hash = self.demo_worker_password_hash.get_secret_value()
        if not admin_username or not worker_username or not self.demo_worker_id.strip():
            raise ValueError(
                "Demo authentication requires admin and worker usernames and a worker ID."
            )
        if admin_username.casefold() == worker_username.casefold():
            raise ValueError("Demo admin and worker usernames must be different.")
        if not admin_hash.startswith("$argon2") or not worker_hash.startswith("$argon2"):
            raise ValueError("Demo credentials must be Argon2 password hashes.")
        return self


settings = Settings()
