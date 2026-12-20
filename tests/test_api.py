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


def test_playback_safety_defaults_disable_flash_and_haptics_by_default():
    response = client.get("/api/v1/playback/safety-defaults")
    assert response.status_code == 200
    policy = response.json()
    assert policy["flash_effects"] is False
    assert policy["strobe_effects"] is False
    assert policy["vibration_enabled"] is False
    assert policy["haptics_require_opt_in"] is True
    assert policy["maximum_audio_peak"] == 0.85


def test_viewer_can_disable_sudden_reveals_and_enable_reduced_motion():
    response = client.post(
        "/api/v1/playback/preferences",
        json={
            "sound_enabled": True,
            "vibration_enabled": False,
            "reduced_motion": True,
            "photosensitivity_safe": True,
            "maximum_audio_peak": 0.7,
            "allow_sudden_reveals": False,
            "allow_haptics": False,
        },
    )
    assert response.status_code == 200
    assert response.json()["reduced_motion"] is True
    assert response.json()["allow_sudden_reveals"] is False
    assert response.json()["maximum_audio_peak"] == 0.7
    assert response.json()["flash_effects"] is False
