from fastapi.testclient import TestClient

from horrorverse.api import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_project_preview():
    response = client.post(
        "/api/v1/projects/preview",
        json={
            "title": "The Last Train",
            "premise": "A night guard hears a train arriving at a station closed for decades.",
            "target_platforms": ["youtube", "instagram"],
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "draft"


def test_invalid_premise_is_rejected():
    response = client.post(
        "/api/v1/projects/preview",
        json={"title": "Short", "premise": "tiny"},
    )
    assert response.status_code == 422


def test_database_health(monkeypatch):
    monkeypatch.setattr("horrorverse.api.check_database_connection", lambda: True)
    response = client.get("/health/database")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "postgresql"}
