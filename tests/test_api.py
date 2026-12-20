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



def test_local_runtime_diagnostics_reports_provider_readiness(tmp_path, monkeypatch):
    from horrorverse.api import settings

    workflow = tmp_path / "workflow.json"
    workflow.write_text("{}", encoding="utf-8")
    voice = tmp_path / "hi_IN-voice.onnx"
    voice.write_bytes(b"model")
    (tmp_path / "hi_IN-voice.onnx.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(settings, "ollama_model", "cached-hi-model")
    monkeypatch.setattr(settings, "comfyui_workflow_path", workflow)
    monkeypatch.setattr(settings, "piper_model_path", voice)
    monkeypatch.setattr("shutil.which", lambda executable: f"/usr/bin/{executable}")

    class FakeOllama:
        def __init__(self, *, model, base_url, timeout_seconds):
            assert model == "cached-hi-model"
            assert timeout_seconds == 5

        def list_models(self):
            return ["cached-hi-model", "other-model"]

    class FakeComfyUI:
        def __init__(self, base_url, timeout_seconds):
            assert timeout_seconds == 3

        def health(self):
            return True

    class FakePiper:
        def __init__(self, model_path, *, executable):
            assert model_path == voice

        def available(self):
            return True

    monkeypatch.setattr("horrorverse.api.OllamaStoryProvider", FakeOllama)
    monkeypatch.setattr("horrorverse.api.ComfyUIClient", FakeComfyUI)
    monkeypatch.setattr("horrorverse.api.PiperTTSProvider", FakePiper)

    response = client.get("/api/v1/diagnostics/local-runtime")
    assert response.status_code == 200
    result = response.json()
    assert result["ollama"]["status"] == "ready"
    assert result["ollama"]["cached_models"] == ["cached-hi-model", "other-model"]
    assert result["comfyui"]["status"] == "ready"
    assert result["comfyui"]["workflow_file_exists"] is True
    assert result["piper"]["status"] == "ready"
    assert result["media_tools"] == {
        "ffmpeg_available": True,
        "ffprobe_available": True,
    }
    assert str(tmp_path) not in response.text


def test_local_runtime_diagnostics_distinguishes_missing_model_and_offline_services(monkeypatch):
    from horrorverse.api import settings

    monkeypatch.setattr(settings, "ollama_model", "not-cached")
    monkeypatch.setattr(settings, "comfyui_workflow_path", None)
    monkeypatch.setattr(settings, "piper_model_path", None)

    class FakeOllama:
        def __init__(self, **kwargs):
            pass

        def list_models(self):
            return ["cached-model"]

    class FakeComfyUI:
        def __init__(self, *args, **kwargs):
            pass

        def health(self):
            return False

    monkeypatch.setattr("horrorverse.api.OllamaStoryProvider", FakeOllama)
    monkeypatch.setattr("horrorverse.api.ComfyUIClient", FakeComfyUI)
    monkeypatch.setattr("shutil.which", lambda executable: None)

    response = client.get("/api/v1/diagnostics/local-runtime")
    result = response.json()
    assert result["ollama"]["status"] == "model_missing"
    assert result["comfyui"]["status"] == "offline"
    assert result["piper"]["status"] == "not_configured"
    assert result["media_tools"]["ffmpeg_available"] is False


def _maya_fake_provider(monkeypatch, *, available=True, voice_seen=None):
    class FakeSpeechResult:
        output_path = None
        character_count = 6

    class FakeMaya:
        def __init__(
            self,
            python_executable,
            *,
            voice,
            model_id,
            language,
            worker_script,
            max_seats,
            timeout_seconds,
        ):
            assert python_executable == "/opt/maya/bin/python"
            assert model_id == "maya-research/maya2-native"
            assert language == "hi"
            assert worker_script is None
            assert max_seats == 1
            assert timeout_seconds == 900
            self.voice = voice
            if voice_seen is not None:
                voice_seen.append(voice)

        def available(self):
            return available

        def synthesize(self, text, output_path):
            assert text == "नमस्ते"
            result = FakeSpeechResult()
            result.output_path = output_path
            result.character_count = len(text)
            return result

    monkeypatch.setattr("horrorverse.api.MayaTTSProvider", FakeMaya)
    return FakeMaya


def test_voice_preview_uses_maya_provider_with_voice_selection(tmp_path, monkeypatch):
    from horrorverse.api import settings

    voices = []
    _maya_fake_provider(monkeypatch, voice_seen=voices)
    monkeypatch.setattr(settings, "tts_provider", "maya")
    monkeypatch.setattr(settings, "maya_python_executable", "/opt/maya/bin/python")
    monkeypatch.setattr(settings, "maya_worker_script", None)
    monkeypatch.setattr(settings, "maya_max_seats", 1)
    monkeypatch.setattr(settings, "maya_timeout_seconds", 900)
    monkeypatch.setattr(settings, "output_dir", tmp_path / "outputs")

    response = client.post(
        "/api/v1/voice/preview",
        json={"text": "नमस्ते", "voice": "Malini"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "generated"
    assert body["provider"] == "maya"
    assert body["voice"] == "Malini"
    assert body["character_count"] == 6
    assert voices == ["Malini"]


def test_voice_preview_maya_defaults_to_vasant(tmp_path, monkeypatch):
    from horrorverse.api import settings

    voices = []
    _maya_fake_provider(monkeypatch, voice_seen=voices)
    monkeypatch.setattr(settings, "tts_provider", "maya")
    monkeypatch.setattr(settings, "maya_python_executable", "/opt/maya/bin/python")
    monkeypatch.setattr(settings, "maya_default_voice", "Vasant")
    monkeypatch.setattr(settings, "maya_worker_script", None)
    monkeypatch.setattr(settings, "output_dir", tmp_path / "outputs")

    response = client.post("/api/v1/voice/preview", json={"text": "नमस्ते"})
    assert response.status_code == 200
    assert response.json()["voice"] == "Vasant"
    assert voices == ["Vasant"]


def test_voice_preview_maya_requires_configured_runtime(monkeypatch):
    from horrorverse.api import settings

    monkeypatch.setattr(settings, "tts_provider", "maya")
    monkeypatch.setattr(settings, "maya_python_executable", None)
    response = client.post("/api/v1/voice/preview", json={"text": "नमस्ते"})
    assert response.status_code == 503
    assert "MAYA_PYTHON_EXECUTABLE" in response.json()["detail"]

    _maya_fake_provider(monkeypatch, available=False)
    monkeypatch.setattr(settings, "maya_python_executable", "/opt/maya/bin/python")
    response = client.post("/api/v1/voice/preview", json={"text": "नमस्ते"})
    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"]


def test_story_voice_render_uses_maya_voice_without_changing_response_shape(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace
    from unittest.mock import patch

    from test_story import _valid_package

    from horrorverse.api import settings
    from horrorverse.story import StoryPackage

    voices = []
    _maya_fake_provider(monkeypatch, voice_seen=voices)
    monkeypatch.setattr(settings, "tts_provider", "maya")
    monkeypatch.setattr(settings, "maya_python_executable", "/opt/maya/bin/python")
    monkeypatch.setattr(settings, "maya_worker_script", None)
    monkeypatch.setattr(settings, "output_dir", tmp_path / "outputs")
    scene_audio = tmp_path / "scene-001.wav"
    output = tmp_path / "story.m4a"

    def fake_render(story, provider, render_dir, output_path):
        assert isinstance(story, StoryPackage)
        assert provider.voice == "Malini"
        return SimpleNamespace(
            output_path=output,
            scene_audio_paths=(scene_audio,),
            total_duration_seconds=60.0,
        )

    with patch("horrorverse.api.render_story_narration", side_effect=fake_render):
        response = client.post(
            "/api/v1/voice/render-story",
            json={"story_package": _valid_package(), "voice": "Malini"},
        )
    assert response.status_code == 200
    assert response.json()["provider"] == "maya"
    assert response.json()["voice"] == "Malini"
    assert response.json()["duration_seconds"] == 60.0
    assert voices == ["Malini"]


def test_local_runtime_diagnostics_reports_maya_readiness(tmp_path, monkeypatch):
    from horrorverse.api import settings

    worker = tmp_path / "maya_tts_worker.py"
    worker.write_text("# worker", encoding="utf-8")
    monkeypatch.setattr(settings, "tts_provider", "maya")
    monkeypatch.setattr(settings, "maya_python_executable", "/opt/maya/bin/python")
    monkeypatch.setattr(settings, "maya_worker_script", worker)
    monkeypatch.setattr("shutil.which", lambda executable: f"/usr/bin/{executable}")

    class FakeOllama:
        def __init__(self, **kwargs):
            pass

        def list_models(self):
            return []

    class FakeComfyUI:
        def __init__(self, *args, **kwargs):
            pass

        def health(self):
            return False

    class FakeMaya:
        def __init__(self, python_executable, **kwargs):
            assert python_executable == "/opt/maya/bin/python"
            self.worker_script = worker

        def available(self):
            return True

    monkeypatch.setattr("horrorverse.api.OllamaStoryProvider", FakeOllama)
    monkeypatch.setattr("horrorverse.api.ComfyUIClient", FakeComfyUI)
    monkeypatch.setattr("horrorverse.api.MayaTTSProvider", FakeMaya)

    response = client.get("/api/v1/diagnostics/local-runtime")
    assert response.status_code == 200
    result = response.json()
    assert result["maya"]["status"] == "ready"
    assert result["maya"]["default_voice"] == "Vasant"
    assert result["selected_tts_provider"] == "maya"
