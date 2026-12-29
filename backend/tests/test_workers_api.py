from sqlalchemy.orm import sessionmaker

from app.database.session import create_database_engine
from app.models.worker import Worker


def _create_worker(api_client, token_factory, **overrides):
    payload = {
        "name": "Lakshmi Devi",
        "phone": "+919876521045",
        "project": "Hyderabad site",
        "projectId": "PRJ-081",
        "role": "Masonry worker",
        "employmentType": "Contract worker",
        "joined": "2026-04-15",
        "language": "te-IN",
    }
    payload.update(overrides)
    return api_client.post(
        "/api/v1/workers",
        json=payload,
        headers=token_factory("admin-1", "admin"),
    )


def test_worker_create_search_retrieve_and_persist(
    api_client,
    token_factory,
    test_session_factory: sessionmaker,
) -> None:
    response = _create_worker(api_client, token_factory)
    assert response.status_code == 201
    worker = response.json()["data"]
    assert worker["name"] == "Lakshmi Devi"
    assert worker["registrationStatus"] == "Pending Verification"
    assert worker["projectId"] == "PRJ-081"
    assert worker["createdAt"].endswith("Z")
    assert "password" not in worker
    worker_id = worker["id"]

    search_response = api_client.get(
        "/api/v1/workers?search=lakshmi&page=1&pageSize=10",
        headers=token_factory("admin-1", "admin"),
    )
    assert search_response.status_code == 200
    assert [item["id"] for item in search_response.json()["data"]] == [worker_id]
    assert search_response.json()["meta"]["pageSize"] == 10
    assert search_response.json()["meta"]["hasMore"] is False

    own_response = api_client.get(
        f"/api/v1/workers/{worker_id}",
        headers=token_factory(worker_id, "worker"),
    )
    assert own_response.status_code == 200
    assert own_response.json()["data"]["phone"] == "+919876521045"

    original_engine = test_session_factory.kw["bind"]
    restarted_engine = create_database_engine(str(original_engine.url))
    restarted_session_factory = sessionmaker(bind=restarted_engine)
    try:
        with restarted_session_factory() as db:
            persisted_worker = db.get(Worker, worker_id)
            assert persisted_worker is not None
            assert persisted_worker.name == "Lakshmi Devi"
    finally:
        restarted_engine.dispose()


def test_worker_validation_conflict_and_missing_record(api_client, token_factory) -> None:
    invalid_phone = _create_worker(
        api_client,
        token_factory,
        name="Invalid Phone",
        phone="555",
    )
    assert invalid_phone.status_code == 422
    assert invalid_phone.json()["error"]["code"] == "VALIDATION_ERROR"

    invalid_language = _create_worker(
        api_client,
        token_factory,
        name="Unsupported Language",
        phone="+919876521046",
        language="hi-IN",
    )
    assert invalid_language.status_code == 422

    first = _create_worker(api_client, token_factory)
    duplicate = _create_worker(
        api_client,
        token_factory,
        name="Duplicate",
    )
    assert first.status_code == 201
    assert duplicate.status_code == 409

    missing = api_client.get(
        "/api/v1/workers/SHR-DOES-NOT-EXIST",
        headers=token_factory("admin-1", "admin"),
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_worker_roles_and_supervisor_project_scope(api_client, token_factory) -> None:
    worker = _create_worker(api_client, token_factory).json()["data"]
    unauthenticated = api_client.get("/api/v1/workers")
    assert unauthenticated.status_code == 401

    forbidden_list = api_client.get(
        "/api/v1/workers",
        headers=token_factory(worker["id"], "worker"),
    )
    assert forbidden_list.status_code == 403

    scoped_list = api_client.get(
        "/api/v1/workers",
        headers=token_factory("supervisor-1", "site_supervisor", ["PRJ-081"]),
    )
    assert scoped_list.status_code == 200
    assert [item["id"] for item in scoped_list.json()["data"]] == [worker["id"]]

    oversized_page = api_client.get(
        "/api/v1/workers?pageSize=101",
        headers=token_factory("admin-1", "admin"),
    )
    assert oversized_page.status_code == 422
