from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database.session import Base, create_database_engine, get_db
from app.main import app
from app.models import Attendance, Complaint, ComplaintStatusHistory, WageRecord, Worker
from app.core.security import create_access_token


@pytest.fixture
def test_session_factory(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    database_path = tmp_path / "api-tests.sqlite"
    test_engine = create_database_engine(f"sqlite:///{database_path}")
    Base.metadata.create_all(bind=test_engine)
    test_session = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )
    yield test_session
    test_engine.dispose()


@pytest.fixture
def api_client(
    test_session_factory: sessionmaker[Session],
) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    client.close()
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def token_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., dict[str, str]]:
    monkeypatch.setattr(
        settings,
        "secret_key",
        SecretStr("unit-test-signing-key-with-at-least-thirty-two-bytes"),
    )

    def make_token(
        subject: str,
        role: str,
        project_ids: list[str] | None = None,
    ) -> dict[str, str]:
        token = create_access_token(
            subject,
            role=role,
            project_ids=project_ids,
        )
        return {"Authorization": f"Bearer {token}"}

    return make_token
