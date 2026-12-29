def _worker_id(api_client, token_factory):
    response = api_client.post(
        "/api/v1/workers",
        json={
            "name": "Ramesh Yadav",
            "phone": "+919876521042",
            "projectId": "PRJ-081",
        },
        headers=token_factory("admin-1", "admin"),
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def _wage_payload(worker_id):
    return {
        "workerId": worker_id,
        "projectId": "PRJ-081",
        "periodStart": "2026-12-01",
        "periodEnd": "2026-12-31",
        "daysWorked": 24,
        "grossAmountPaise": 2040000,
        "deductionsPaise": 0,
        "netAmountPaise": 2040000,
        "amountPaidPaise": 1700000,
        "amountPendingPaise": 340000,
        "currency": "INR",
    }


def test_wage_create_retrieve_and_worker_scoping(api_client, token_factory) -> None:
    worker_id = _worker_id(api_client, token_factory)
    created = api_client.post(
        "/api/v1/wages",
        json=_wage_payload(worker_id),
        headers=token_factory("admin-1", "admin"),
    )
    assert created.status_code == 201
    record = created.json()["data"]
    assert record["status"] == "Partially Paid"
    assert record["amountPendingPaise"] == 340000
    assert record["pendingWage"] == 3400
    assert record["dailyWage"] == 850

    listed = api_client.get(
        f"/api/v1/wages?workerId={worker_id}&status=Partially%20Paid",
        headers=token_factory("admin-1", "admin"),
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["data"]] == [record["id"]]
    assert listed.json()["meta"]["totals"] == {
        "grossAmountPaise": 2040000,
        "netAmountPaise": 2040000,
        "amountPaidPaise": 1700000,
        "amountPendingPaise": 340000,
        "currency": "INR",
    }

    own = api_client.get(
        f"/api/v1/workers/{worker_id}/wages",
        headers=token_factory(worker_id, "worker"),
    )
    assert own.status_code == 200
    assert own.json()["data"][0]["id"] == record["id"]

    missing_worker = api_client.get(
        "/api/v1/workers/SHR-MISSING/wages",
        headers=token_factory("admin-1", "admin"),
    )
    assert missing_worker.status_code == 404


def test_wage_validation_missing_worker_and_forbidden_role(api_client, token_factory) -> None:
    worker_id = _worker_id(api_client, token_factory)
    invalid_math = _wage_payload(worker_id)
    invalid_math["netAmountPaise"] = 1
    invalid = api_client.post(
        "/api/v1/wages",
        json=invalid_math,
        headers=token_factory("admin-1", "admin"),
    )
    assert invalid.status_code == 422

    fractional_money = _wage_payload(worker_id)
    fractional_money["grossAmountPaise"] = 2040000.5
    invalid_integer = api_client.post(
        "/api/v1/wages",
        json=fractional_money,
        headers=token_factory("admin-1", "admin"),
    )
    assert invalid_integer.status_code == 422

    absent_worker = _wage_payload("SHR-MISSING")
    missing = api_client.post(
        "/api/v1/wages",
        json=absent_worker,
        headers=token_factory("admin-1", "admin"),
    )
    assert missing.status_code == 404

    forbidden = api_client.post(
        "/api/v1/wages",
        json=_wage_payload(worker_id),
        headers=token_factory(worker_id, "worker"),
    )
    assert forbidden.status_code == 403
