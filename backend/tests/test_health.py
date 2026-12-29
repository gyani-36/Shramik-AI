def test_health(api_client, monkeypatch) -> None:
    monkeypatch.setattr("app.main.check_database_connection", lambda: None)
    response = api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
