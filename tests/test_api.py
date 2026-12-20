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



def test_voice_preview_requires_explicit_local_model(monkeypatch):
    monkeypatch.setattr("horrorverse.api.settings.piper_model_path", None)
    response = client.post("/api/v1/voice/preview", json={"text": "नमस्ते"})
    assert response.status_code == 503
    assert "PIPER_MODEL_PATH" in response.json()["detail"]


def test_voice_preview_uses_configured_local_piper(tmp_path, monkeypatch):
    model = tmp_path / "hi_IN-voice.onnx"
    model.write_bytes(b"model")
    monkeypatch.setattr("horrorverse.api.settings.piper_model_path", model)
    monkeypatch.setattr("horrorverse.api.settings.output_dir", tmp_path / "outputs")

    class FakeSpeechResult:
        output_path = tmp_path / "outputs" / "previews" / "voice.wav"
        character_count = 6

    class FakePiper:
        def __init__(self, model_path, *, executable):
            assert model_path == model
            assert executable == "piper"

        def synthesize(self, text, output_path):
            assert text == "नमस्ते"
            return FakeSpeechResult()

    monkeypatch.setattr("horrorverse.api.PiperTTSProvider", FakePiper)
    response = client.post("/api/v1/voice/preview", json={"text": "नमस्ते"})
    assert response.status_code == 200
    assert response.json()["status"] == "generated"
    assert response.json()["character_count"] == 6



def test_story_voice_render_requires_local_voice_model(monkeypatch):
    monkeypatch.setattr("horrorverse.api.settings.piper_model_path", None)
    response = client.post(
        "/api/v1/voice/render-story",
        json={"story_package": {"title": "The Last Train"}},
    )
    assert response.status_code == 503


def test_story_voice_render_returns_scene_audio_paths(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import patch

    from test_story import _valid_package

    from horrorverse.story import StoryPackage

    model = tmp_path / "hi_IN-voice.onnx"
    model.write_bytes(b"model")
    monkeypatch.setattr("horrorverse.api.settings.piper_model_path", model)
    monkeypatch.setattr("horrorverse.api.settings.output_dir", tmp_path / "outputs")
    scene_audio = tmp_path / "scene-001.wav"
    output = tmp_path / "story.m4a"

    def fake_render(story, provider, render_dir, output_path):
        assert isinstance(story, StoryPackage)
        return SimpleNamespace(
            output_path=output,
            scene_audio_paths=(scene_audio,),
            total_duration_seconds=60.0,
        )

    with patch("horrorverse.api.render_story_narration", side_effect=fake_render):
        response = client.post(
            "/api/v1/voice/render-story",
            json={"story_package": _valid_package()},
        )
    assert response.status_code == 200
    assert response.json()["status"] == "generated"
    assert response.json()["duration_seconds"] == 60.0
    assert response.json()["scene_audio_paths"] == [scene_audio.as_posix()]



def test_local_studio_home_serves_dashboard():
    response = client.get("/")
    assert response.status_code == 200
    assert "HORRORVERSE AI" in response.text
    assert "Create project" in response.text



def test_project_export_route_serves_only_known_local_files(tmp_path, monkeypatch):
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Export test",
            "premise": "A station guard hears footsteps after closing.",
        },
    ).json()
    monkeypatch.setattr("horrorverse.api.settings.output_dir", tmp_path)
    export_dir = tmp_path / "projects" / str(project["id"]) / "exports"
    export_dir.mkdir(parents=True)
    (export_dir / "episode-master.mp4").write_bytes(b"fake-mp4")
    response = client.get(
        f"/api/v1/projects/{project['id']}/exports/episode-master.mp4"
    )
    assert response.status_code == 200
    assert response.content == b"fake-mp4"
    assert client.get(
        f"/api/v1/projects/{project['id']}/exports/../../.env"
    ).status_code == 404
    assert client.get(
        f"/api/v1/projects/{project['id']}/exports/private.txt"
    ).status_code == 404
