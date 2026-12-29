from sqlalchemy.exc import SQLAlchemyError


def test_health_reports_database_failure(api_client, monkeypatch) -> None:
    def fail_database_check() -> None:
        raise SQLAlchemyError("details must not be returned")

    monkeypatch.setattr("app.main.check_database_connection", fail_database_check)
    response = api_client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database connection unavailable"}
