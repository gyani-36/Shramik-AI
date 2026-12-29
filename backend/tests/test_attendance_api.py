from datetime import date


def _worker_id(api_client, token_factory):
    response = api_client.post(
        "/api/v1/workers",
        json={
            "name": "Ramesh Yadav",
            "phone": "+919876521041",
            "projectId": "PRJ-081",
        },
        headers=token_factory("admin-1", "admin"),
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def test_attendance_create_retrieve_and_duplicate_conflict(api_client, token_factory) -> None:
    worker_id = _worker_id(api_client, token_factory)
    payload = {
        "workerId": worker_id,
        "projectId": "PRJ-081",
        "date": date.today().isoformat(),
        "status": "Present",
        "checkIn": "2026-12-29T03:30:00Z",
        "note": "Recorded by site supervisor",
    }
    created = api_client.post(
        "/api/v1/attendance",
        json=payload,
        headers=token_factory("admin-1", "admin"),
    )
    assert created.status_code == 201
    attendance = created.json()["data"]
    assert attendance["workerId"] == worker_id
    assert attendance["worker"] == "Ramesh Yadav"
    assert attendance["status"] == "Present"
    assert attendance["source"] == "admin"

    listed = api_client.get(
        f"/api/v1/attendance?workerId={worker_id}&status=Present",
        headers=token_factory("admin-1", "admin"),
    )
    assert listed.status_code == 200
    assert [record["id"] for record in listed.json()["data"]] == [attendance["id"]]

    duplicate = api_client.post(
        "/api/v1/attendance",
        json=payload,
        headers=token_factory("admin-1", "admin"),
    )
    assert duplicate.status_code == 409


def test_attendance_invalid_data_missing_worker_and_worker_scope(
    api_client,
    token_factory,
) -> None:
    worker_id = _worker_id(api_client, token_factory)
    invalid = api_client.post(
        "/api/v1/attendance",
        json={
            "workerId": worker_id,
            "date": "2026-12-29",
            "status": "Late",
        },
        headers=token_factory("admin-1", "admin"),
    )
    assert invalid.status_code == 422

    invalid_time_order = api_client.post(
        "/api/v1/attendance",
        json={
            "workerId": worker_id,
            "date": "2026-12-29",
            "status": "Present",
            "checkIn": "2026-12-29T10:00:00Z",
            "checkOut": "2026-12-29T09:00:00Z",
        },
        headers=token_factory("admin-1", "admin"),
    )
    assert invalid_time_order.status_code == 422

    absent_worker = api_client.post(
        "/api/v1/attendance",
        json={
            "workerId": "SHR-MISSING",
            "date": "2026-12-29",
            "status": "Present",
        },
        headers=token_factory("admin-1", "admin"),
    )
    assert absent_worker.status_code == 404

    own = api_client.get(
        f"/api/v1/attendance?workerId={worker_id}",
        headers=token_factory(worker_id, "worker"),
    )
    assert own.status_code == 200
    forbidden = api_client.get(
        "/api/v1/attendance",
        headers=token_factory("other-worker", "worker"),
    )
    assert forbidden.status_code == 200
    assert forbidden.json()["data"] == []
