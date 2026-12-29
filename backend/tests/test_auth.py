from datetime import datetime, timedelta, timezone

import jwt
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, settings
from app.core.security import hash_password
from app.models.worker import Worker
from app.services import authentication as authentication_service

ADMIN_USERNAME = "demo-admin@example.test"
ADMIN_PASSWORD = "test-admin-password-only"
WORKER_USERNAME = "demo-worker@example.test"
WORKER_PASSWORD = "test-worker-password-only"
DEMO_WORKER_ID = "SHR-DEMO-001"


@pytest.fixture
def demo_credentials(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(
        settings,
        "secret_key",
        SecretStr("unit-test-signing-key-with-at-least-thirty-two-bytes"),
    )
    monkeypatch.setattr(settings, "demo_auth_enabled", True)
    monkeypatch.setattr(settings, "demo_admin_username", ADMIN_USERNAME)
    monkeypatch.setattr(
        settings,
        "demo_admin_password_hash",
        SecretStr(hash_password(ADMIN_PASSWORD)),
    )
    monkeypatch.setattr(settings, "demo_worker_username", WORKER_USERNAME)
    monkeypatch.setattr(
        settings,
        "demo_worker_password_hash",
        SecretStr(hash_password(WORKER_PASSWORD)),
    )
    monkeypatch.setattr(settings, "demo_worker_id", DEMO_WORKER_ID)
    return {
        "admin_username": ADMIN_USERNAME,
        "admin_password": ADMIN_PASSWORD,
        "worker_username": WORKER_USERNAME,
        "worker_password": WORKER_PASSWORD,
    }


def seed_worker(
    test_session_factory: sessionmaker[Session],
    worker_id: str = DEMO_WORKER_ID,
) -> None:
    with test_session_factory() as db:
        worker_number = worker_id[-1]
        db.add(
            Worker(
                id=worker_id,
                name=f"Demo worker {worker_id}",
                phone=f"+91987654300{worker_number}",
                language="te-IN",
                registration_status="Active",
            )
        )
        db.commit()


def login(client, username: str, password: str) -> dict:
    response = client.post(
        "/api/v1/auth/token",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["data"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_login_returns_token_and_current_user(
    api_client,
    demo_credentials: dict[str, str],
) -> None:
    result = login(
        api_client,
        demo_credentials["admin_username"],
        demo_credentials["admin_password"],
    )

    assert result["tokenType"] == "Bearer"
    assert result["expiresIn"] == settings.access_token_expire_minutes * 60
    assert result["user"] == {"id": "demo-admin", "role": "admin"}
    current_user = api_client.get("/api/v1/me", headers=bearer(result["accessToken"]))
    admin_resource = api_client.get(
        "/api/v1/workers",
        headers=bearer(result["accessToken"]),
    )
    assert current_user.status_code == 200
    assert current_user.json()["data"] == result["user"]
    assert admin_resource.status_code == 200


def test_worker_login_is_scoped_to_its_own_records(
    api_client,
    demo_credentials: dict[str, str],
    test_session_factory: sessionmaker[Session],
) -> None:
    seed_worker(test_session_factory)
    seed_worker(test_session_factory, "SHR-DEMO-002")
    result = login(
        api_client,
        demo_credentials["worker_username"],
        demo_credentials["worker_password"],
    )
    headers = bearer(result["accessToken"])

    assert result["user"] == {
        "id": f"demo-worker:{DEMO_WORKER_ID}",
        "role": "worker",
        "workerId": DEMO_WORKER_ID,
        "language": "te-IN",
    }
    own_profile = api_client.get(
        f"/api/v1/workers/{DEMO_WORKER_ID}",
        headers=headers,
    )
    other_profile = api_client.get("/api/v1/workers/SHR-DEMO-002", headers=headers)
    forbidden_admin_action = api_client.post(
        "/api/v1/workers",
        headers=headers,
        json={"name": "Unauthorized", "phone": "+919876543210"},
    )

    assert own_profile.status_code == 200
    assert other_profile.status_code == 404
    assert forbidden_admin_action.status_code == 403


@pytest.mark.parametrize("account_type", ["admin", "worker"])
def test_login_passes_plain_argon2_hash_to_verifier(
    api_client,
    demo_credentials: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    test_session_factory: sessionmaker[Session],
    account_type: str,
) -> None:
    if account_type == "worker":
        seed_worker(test_session_factory)
        username = demo_credentials["worker_username"]
        password = demo_credentials["worker_password"]
        configured_hash = settings.demo_worker_password_hash.get_secret_value()
    else:
        username = demo_credentials["admin_username"]
        password = demo_credentials["admin_password"]
        configured_hash = settings.demo_admin_password_hash.get_secret_value()

    received_hashes: list[str] = []

    def verify_password(plain_password: str, password_hash: str) -> bool:
        assert isinstance(password_hash, str)
        assert plain_password == password
        received_hashes.append(password_hash)
        return True

    monkeypatch.setattr(
        authentication_service,
        "verify_password",
        verify_password,
    )
    response = api_client.post(
        "/api/v1/auth/token",
        json={"username": username, "password": password},
    )

    assert response.status_code == 200
    assert received_hashes == [configured_hash]


@pytest.mark.parametrize(
    "configured_hash",
    [SecretStr(""), None, "not-a-valid-argon2-hash"],
)
def test_missing_or_invalid_password_hash_fails_safely(
    api_client,
    demo_credentials: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    configured_hash: SecretStr | str | None,
) -> None:
    monkeypatch.setattr(settings, "demo_admin_password_hash", configured_hash)
    response = api_client.post(
        "/api/v1/auth/token",
        json={
            "username": demo_credentials["admin_username"],
            "password": demo_credentials["admin_password"],
        },
    )

    assert response.status_code == 503
    assert response.json()["error"]["message"] == (
        "Demo authentication configuration is invalid."
    )
    assert "not-a-valid-argon2-hash" not in response.text


def test_login_rejects_unknown_user_and_wrong_password(
    api_client,
    demo_credentials: dict[str, str],
) -> None:
    wrong_password = api_client.post(
        "/api/v1/auth/token",
        json={
            "username": demo_credentials["admin_username"],
            "password": "not-the-configured-password",
        },
    )
    unknown_user = api_client.post(
        "/api/v1/auth/token",
        json={"username": "unknown@example.test", "password": "any-password"},
    )

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json()["error"]["message"] == unknown_user.json()["error"]["message"]
    assert "not-the-configured-password" not in wrong_password.text


def test_demo_login_is_disabled_unless_explicitly_enabled(
    api_client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "demo_auth_enabled", False)
    response = api_client.post(
        "/api/v1/auth/token",
        json={"username": "demo@example.test", "password": "test-password"},
    )
    assert response.status_code == 503


def test_demo_login_is_rejected_outside_development_even_if_flag_is_set(
    api_client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "demo_auth_enabled", True)
    response = api_client.post(
        "/api/v1/auth/token",
        json={"username": "demo@example.test", "password": "test-password"},
    )

    assert response.status_code == 503


def test_demo_auth_is_disabled_in_default_settings() -> None:
    default_settings = Settings(_env_file=None)

    assert default_settings.app_env == "production"
    assert default_settings.demo_auth_enabled is False


def test_demo_auth_configuration_rejects_non_development_environment() -> None:
    admin_hash = hash_password("test-admin-password")
    worker_hash = hash_password("test-worker-password")
    with pytest.raises(ValidationError, match="only be used in development"):
        Settings(
            _env_file=None,
            app_env="production",
            demo_auth_enabled=True,
            demo_admin_username="admin@example.test",
            demo_admin_password_hash=SecretStr(admin_hash),
            demo_worker_username="worker@example.test",
            demo_worker_password_hash=SecretStr(worker_hash),
            demo_worker_id=DEMO_WORKER_ID,
        )


def test_me_rejects_invalid_and_expired_tokens(
    api_client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        settings,
        "secret_key",
        SecretStr("unit-test-signing-key-with-at-least-thirty-two-bytes"),
    )
    invalid = api_client.get("/api/v1/me", headers={"Authorization": "Bearer invalid"})
    assert invalid.status_code == 401

    expired_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired_token = jwt.encode(
        {
            "sub": DEMO_WORKER_ID,
            "role": "worker",
            "workerId": DEMO_WORKER_ID,
            "accountId": f"demo-worker:{DEMO_WORKER_ID}",
            "iat": expired_at - timedelta(minutes=5),
            "exp": expired_at,
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
        },
        settings.secret_key.get_secret_value(),
        algorithm="HS256",
    )
    expired = api_client.get("/api/v1/me", headers=bearer(expired_token))
    assert expired.status_code == 401

    wrong_audience_token = jwt.encode(
        {
            "sub": "admin-1",
            "role": "admin",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "iss": settings.jwt_issuer,
            "aud": "wrong-audience",
        },
        settings.secret_key.get_secret_value(),
        algorithm="HS256",
    )
    wrong_audience = api_client.get(
        "/api/v1/me",
        headers=bearer(wrong_audience_token),
    )
    assert wrong_audience.status_code == 401

    wrong_issuer_token = jwt.encode(
        {
            "sub": "admin-1",
            "role": "admin",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "iss": "wrong-issuer",
            "aud": settings.jwt_audience,
        },
        settings.secret_key.get_secret_value(),
        algorithm="HS256",
    )
    wrong_issuer = api_client.get(
        "/api/v1/me",
        headers=bearer(wrong_issuer_token),
    )
    assert wrong_issuer.status_code == 401


def test_current_user_includes_supervisor_project_scope(
    api_client,
    token_factory,
) -> None:
    response = api_client.get(
        "/api/v1/me",
        headers=token_factory(
            "supervisor-1",
            "site_supervisor",
            ["project-2", "project-1"],
        ),
    )

    assert response.status_code == 200
    assert response.json()["data"]["projectIds"] == ["project-1", "project-2"]
