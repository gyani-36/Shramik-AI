def _worker_id(api_client, token_factory, phone="+919876521043", name="Ramesh Yadav"):
    response = api_client.post(
        "/api/v1/workers",
        json={"name": name, "phone": phone, "projectId": "PRJ-081"},
        headers=token_factory("admin-1", "admin"),
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def _complaint_headers(token_factory, worker_id, idempotency_key):
    return {
        **token_factory(worker_id, "worker"),
        "Idempotency-Key": idempotency_key,
    }


def test_complaint_submission_listing_and_status_transitions(
    api_client,
    token_factory,
) -> None:
    worker_id = _worker_id(api_client, token_factory)
    other_worker_id = _worker_id(
        api_client,
        token_factory,
        phone="+919876521044",
        name="Lakshmi Devi",
    )
    payload = {
        "category": "Wage discrepancy",
        "description": "Two approved overtime shifts are missing from my wage statement.",
        "evidenceFiles": [],
    }
    created = api_client.post(
        "/api/v1/complaints",
        json=payload,
        headers={
            **_complaint_headers(token_factory, worker_id, "complaint-key-001"),
            "X-Request-Id": "test-complaint-request",
        },
    )
    assert created.status_code == 201
    complaint = created.json()["data"]
    assert complaint["workerId"] == worker_id
    assert complaint["worker"] == "Ramesh Yadav"
    assert complaint["status"] == "Pending"
    assert complaint["evidence"] is False
    assert complaint["evidenceFiles"] == []
    assert complaint["statusHistory"][0]["actorId"] == worker_id

    retry = api_client.post(
        "/api/v1/complaints",
        json=payload,
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-001"),
    )
    assert retry.status_code == 201
    assert retry.json()["data"]["id"] == complaint["id"]

    conflicting_retry = api_client.post(
        "/api/v1/complaints",
        json={**payload, "description": "Different request body."},
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-001"),
    )
    assert conflicting_retry.status_code == 409
    assert conflicting_retry.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    worker_list = api_client.get(
        "/api/v1/complaints?status=Pending",
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-002"),
    )
    assert [item["id"] for item in worker_list.json()["data"]] == [complaint["id"]]
    other_list = api_client.get(
        "/api/v1/complaints",
        headers=_complaint_headers(token_factory, other_worker_id, "complaint-key-003"),
    )
    assert other_list.json()["data"] == []

    review = api_client.patch(
        f"/api/v1/complaints/{complaint['id']}/status",
        json={
            "status": "Under Review",
            "reason": "Assigned to the authorized grievance review queue.",
        },
        headers={
            **token_factory("admin-1", "admin"),
            "X-Request-Id": "test-status-request",
        },
    )
    assert review.status_code == 200
    assert review.json()["data"]["status"] == "Under Review"
    assert review.json()["data"]["statusHistory"][-1]["requestId"] == "test-status-request"

    resolved = api_client.patch(
        f"/api/v1/complaints/{complaint['id']}/status",
        json={"status": "Resolved", "reason": "Review completed."},
        headers=token_factory("admin-1", "admin"),
    )
    assert resolved.status_code == 200
    assert resolved.json()["data"]["status"] == "Resolved"
    assert len(resolved.json()["data"]["statusHistory"]) == 3

    reopened = api_client.patch(
        f"/api/v1/complaints/{complaint['id']}/status",
        json={"status": "Under Review", "reason": "Attempt to reopen."},
        headers=token_factory("admin-1", "admin"),
    )
    assert reopened.status_code == 409
    assert reopened.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_complaint_invalid_payload_status_and_missing_records(
    api_client,
    token_factory,
) -> None:
    worker_id = _worker_id(api_client, token_factory)
    forged_worker = api_client.post(
        "/api/v1/complaints",
        json={
            "workerId": "SHR-OTHER",
            "category": "Harassment",
            "description": "This reporter ID must not be accepted.",
        },
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-004"),
    )
    assert forged_worker.status_code == 422

    evidence_not_supported = api_client.post(
        "/api/v1/complaints",
        json={
            "category": "Workplace safety",
            "description": "Missing safety barriers.",
            "evidenceFiles": ["upload-123"],
        },
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-005"),
    )
    assert evidence_not_supported.status_code == 422

    created = api_client.post(
        "/api/v1/complaints",
        json={
            "category": "Workplace safety",
            "description": "Missing safety barriers.",
        },
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-006"),
    )
    complaint_id = created.json()["data"]["id"]
    invalid_status = api_client.patch(
        f"/api/v1/complaints/{complaint_id}/status",
        json={"status": "Approved", "reason": "Not a complaint status."},
        headers=token_factory("admin-1", "admin"),
    )
    assert invalid_status.status_code == 422

    missing = api_client.get(
        "/api/v1/complaints/CMP-MISSING",
        headers=token_factory("admin-1", "admin"),
    )
    assert missing.status_code == 404

    foreign_detail = api_client.get(
        f"/api/v1/complaints/{complaint_id}",
        headers=token_factory("SHR-OTHER", "worker"),
    )
    assert foreign_detail.status_code == 404


def test_complaint_status_update_requires_admin_role(api_client, token_factory) -> None:
    worker_id = _worker_id(api_client, token_factory)
    created = api_client.post(
        "/api/v1/complaints",
        json={
            "category": "Delayed salary",
            "description": "The last wage payment has not arrived.",
        },
        headers=_complaint_headers(token_factory, worker_id, "complaint-key-007"),
    )
    response = api_client.patch(
        f"/api/v1/complaints/{created.json()['data']['id']}/status",
        json={"status": "Under Review", "reason": "Assign for review."},
        headers=token_factory("worker-2", "worker"),
    )
    assert response.status_code == 403
