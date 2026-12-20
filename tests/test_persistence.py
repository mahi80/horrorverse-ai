from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from horrorverse.api import app
from horrorverse.database import get_db
from horrorverse.models import Base
from horrorverse.story import StoryPackage


@pytest.fixture()
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(test_engine)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


def test_project_crud_and_nested_records(client):
    created = client.post(
        "/api/v1/projects",
        json={
            "title": "The Last Train",
            "premise": "A night guard hears a train arriving at a station closed for decades.",
            "target_platforms": ["youtube"],
            "target_duration_minutes": 12,
        },
    )
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]

    fetched = client.get(f"/api/v1/projects/{project_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "The Last Train"

    updated = client.patch(f"/api/v1/projects/{project_id}", json={"title": "The Last Train: Redux"})
    assert updated.status_code == 200
    assert updated.json()["title"] == "The Last Train: Redux"

    character = client.post(
        f"/api/v1/projects/{project_id}/characters",
        json={"name": "The Conductor", "description": "A silent figure in an old uniform."},
    )
    assert character.status_code == 201
    character_id = character.json()["id"]
    assert client.get(f"/api/v1/projects/{project_id}/characters").json()[0]["name"] == "The Conductor"
    renamed = client.patch(
        f"/api/v1/projects/{project_id}/characters/{character_id}",
        json={"name": "The Night Conductor"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "The Night Conductor"

    scene = client.post(
        f"/api/v1/projects/{project_id}/scenes",
        json={"sequence_number": 1, "narration": "The station clock stops.", "duration_seconds": 8},
    )
    assert scene.status_code == 201
    scene_id = scene.json()["id"]
    assert client.get(f"/api/v1/projects/{project_id}/scenes").json()[0]["sequence_number"] == 1
    revised_scene = client.patch(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}",
        json={"duration_seconds": 12},
    )
    assert revised_scene.status_code == 200
    assert revised_scene.json()["duration_seconds"] == 12
    assert client.delete(f"/api/v1/projects/{project_id}/scenes/{scene_id}").status_code == 204
    assert client.delete(
        f"/api/v1/projects/{project_id}/characters/{character_id}"
    ).status_code == 204

    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_nested_resources_require_existing_project(client):
    assert client.post(
        "/api/v1/projects/999/characters",
        json={"name": "Nobody"},
    ).status_code == 404
    assert client.post(
        "/api/v1/projects/999/scenes",
        json={"sequence_number": 1},
    ).status_code == 404


def test_render_job_lifecycle_is_persistent_and_validated(client):
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Render queue",
            "premise": "A haunted studio produces a film after midnight.",
        },
    ).json()
    project_id = project["id"]
    created = client.post(
        f"/api/v1/projects/{project_id}/render-jobs",
        json={"job_type": "episode_render"},
    )
    assert created.status_code == 201
    job = created.json()
    assert job["state"] == "queued"
    assert job["progress_percent"] == 0
    job_id = job["id"]

    started = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job_id}",
        json={"state": "running", "progress_percent": 25},
    )
    assert started.status_code == 200
    assert started.json()["started_at"] is not None

    progress = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job_id}",
        json={"state": "running", "progress_percent": 70},
    )
    assert progress.json()["progress_percent"] == 70
    stale_progress = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job_id}",
        json={"state": "running", "progress_percent": 30},
    )
    assert stale_progress.json()["progress_percent"] == 70

    completed = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job_id}",
        json={"state": "completed", "progress_percent": 90},
    )
    assert completed.status_code == 200
    assert completed.json()["progress_percent"] == 100
    assert completed.json()["finished_at"] is not None

    invalid = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job_id}",
        json={"state": "running", "progress_percent": 50},
    )
    assert invalid.status_code == 409
    assert client.get(
        f"/api/v1/projects/{project_id}/render-jobs"
    ).json()[0]["state"] == "completed"


def test_render_job_failure_summary_and_project_scoping(client):
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Failure handling",
            "premise": "A projector shows a scene that has not happened yet.",
        },
    ).json()
    project_id = project["id"]
    job = client.post(
        f"/api/v1/projects/{project_id}/render-jobs",
        json={"job_type": "teaser_render"},
    ).json()
    failed = client.patch(
        f"/api/v1/projects/{project_id}/render-jobs/{job['id']}",
        json={
            "state": "failed",
            "progress_percent": 35,
            "error_summary": "FFmpeg encoder exited unexpectedly",
        },
    )
    assert failed.status_code == 200
    assert failed.json()["error_summary"] == "FFmpeg encoder exited unexpectedly"
    assert failed.json()["finished_at"] is not None
    assert client.get(
        f"/api/v1/projects/999/render-jobs/{job['id']}"
    ).status_code == 404


def test_render_job_rejects_invalid_progress(client):
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Progress validation",
            "premise": "A ghost rewinds every completed scene.",
        },
    ).json()
    response = client.post(
        f"/api/v1/projects/{project['id']}/render-jobs",
        json={"job_type": "episode_render"},
    )
    job_id = response.json()["id"]
    invalid = client.patch(
        f"/api/v1/projects/{project['id']}/render-jobs/{job_id}",
        json={"state": "running", "progress_percent": 120},
    )
    assert invalid.status_code == 422



def test_comfyui_asset_import_review_and_timeline_api(client, tmp_path, monkeypatch):
    from horrorverse.api import settings

    comfy_output = tmp_path / "comfy-output"
    managed_output = tmp_path / "managed-output"
    (comfy_output / "horrorverse").mkdir(parents=True)
    (comfy_output / "horrorverse" / "frame.png").write_bytes(b"test-image")
    monkeypatch.setattr(settings, "comfyui_output_dir", comfy_output)
    monkeypatch.setattr(settings, "output_dir", managed_output)

    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Fear Asset API",
            "premise": "A night watchman sees a figure in an empty corridor.",
        },
    ).json()
    project_id = project["id"]
    scene = client.post(
        f"/api/v1/projects/{project_id}/scenes",
        json={"sequence_number": 1, "duration_seconds": 15},
    ).json()
    scene_id = scene["id"]

    imported = client.post(
        f"/api/v1/projects/{project_id}/assets/import-comfyui",
        json={
            "scene_id": scene_id,
            "filename": "frame.png",
            "subfolder": "horrorverse",
            "source_type": "output",
            "prompt_id": "queue-123",
            "generation_metadata": {"seed": 42},
        },
    )
    assert imported.status_code == 201
    asset = imported.json()
    assert asset["metadata_json"]["review_status"] == "pending"
    assert client.get(f"/api/v1/projects/{project_id}/render-timeline").status_code == 409

    reviewed = client.patch(
        f"/api/v1/projects/{project_id}/assets/{asset['id']}/review",
        json={"approved": True, "reviewer": "Director", "notes": "Looks consistent."},
    )
    assert reviewed.status_code == 200
    timeline = client.get(f"/api/v1/projects/{project_id}/render-timeline")
    assert timeline.status_code == 200
    assert timeline.json()[0]["duration_seconds"] == 15
    assert Path(timeline.json()[0]["media_path"]).is_file()

    from horrorverse.ffmpeg import FFmpegRenderer, RenderResult

    def fake_render(self, scenes, output_path, **kwargs):
        assert len(scenes) == 1
        assert scenes[0].media_path.is_file()
        assert scenes[0].duration_seconds == 15
        assert kwargs["width"] == 1280
        return RenderResult(output_path, 15.0, 1280, 720)

    monkeypatch.setattr(FFmpegRenderer, "render", fake_render)
    rendered = client.post(
        f"/api/v1/projects/{project_id}/render-approved",
        json={"width": 1280, "height": 720, "fit_mode": "cover"},
    )
    assert rendered.status_code == 200
    assert rendered.json()["status"] == "rendered"
    assert rendered.json()["duration_seconds"] == 15.0

    assert client.get("/api/v1/projects/999/assets").status_code == 404
    assert client.patch(
        f"/api/v1/projects/{project_id}/assets/999/review",
        json={"approved": True, "reviewer": "Director"},
    ).status_code == 404



def test_project_narration_is_persisted_pending_review(client, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import patch

    from test_story import _valid_package

    project_response = client.post(
        "/api/v1/projects",
        json={
            "title": "Narrated episode",
            "premise": "A night guard hears a train arriving at a closed station.",
        },
    )
    assert project_response.status_code == 201, project_response.text
    project = project_response.json()
    scene = client.post(
        f"/api/v1/projects/{project['id']}/scenes",
        json={
            "sequence_number": 1,
            "narration": "The station clock stops.",
            "duration_seconds": 60,
        },
    )
    assert scene.status_code == 201
    model = tmp_path / "hi_IN-voice.onnx"
    model.write_bytes(b"model")
    output_root = tmp_path / "outputs"
    monkeypatch.setattr("horrorverse.api.settings.piper_model_path", model)
    monkeypatch.setattr("horrorverse.api.settings.output_dir", output_root)
    staged = tmp_path / "staged" / "narration.m4a"
    staged.parent.mkdir(parents=True)
    staged.write_bytes(b"narration-audio")

    fake_result = SimpleNamespace(
        output_path=staged,
        scene_audio_paths=(),
        total_duration_seconds=60.0,
    )
    with patch("horrorverse.api.render_story_narration", return_value=fake_result):
        response = client.post(
            f"/api/v1/projects/{project['id']}/voice/render-narration",
            json={"story_package": _valid_package()},
        )
    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset["asset_type"] == "narration_track"
    assert asset["metadata_json"]["review_status"] == "pending"
    media = client.get(
        f"/api/v1/projects/{project['id']}/assets/{asset['id']}/media"
    )
    assert media.status_code == 200
    assert media.headers["content-type"] == "audio/mp4"
    assert media.content == b"narration-audio"
    review = client.patch(
        f"/api/v1/projects/{project['id']}/assets/{asset['id']}/review",
        json={"approved": True, "reviewer": "Director"},
    )
    assert review.status_code == 200
    assert review.json()["metadata_json"]["review_status"] == "approved"



def test_local_story_generation_persists_story_characters_and_scenes(
    client, tmp_path, monkeypatch
):
    from unittest.mock import patch

    from test_story import _valid_package

    project_response = client.post(
        "/api/v1/projects",
        json={
            "title": "The Last Train",
            "premise": "A night guard hears a train at a station closed for decades.",
            "language": "hi",
            "target_duration_minutes": 10,
        },
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["id"]
    output_root = tmp_path / "outputs"
    monkeypatch.setattr("horrorverse.api.settings.output_dir", output_root)

    class FakeOllama:
        def __init__(self, *, model, base_url, timeout_seconds=None):
            assert model == "llama3.1:8b"
            assert base_url == "http://127.0.0.1:11434"

        def generate_story_package(self, premise, target_minutes, *, language):
            assert "night guard" in premise
            assert target_minutes == 10
            assert language == "hi"
            return StoryPackage.model_validate(_valid_package())

    with patch("horrorverse.api.OllamaStoryProvider", FakeOllama):
        response = client.post(
            f"/api/v1/projects/{project_id}/generate-story",
            json={"target_duration_minutes": 10, "language": "hi"},
        )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "The Last Train"
    assert len(client.get(f"/api/v1/projects/{project_id}/scenes").json()) == 1
    assert len(client.get(f"/api/v1/projects/{project_id}/characters").json()) == 1
    assets = client.get(f"/api/v1/projects/{project_id}/assets").json()
    story_asset = next(asset for asset in assets if asset["asset_type"] == "story_package")
    assert story_asset["metadata_json"]["review_status"] == "pending"
    assert (output_root / story_asset["relative_path"]).is_file()
    restored = client.get(f"/api/v1/projects/{project_id}/story-package")
    assert restored.status_code == 200
    assert restored.json()["story_package"]["title"] == "The Last Train"
    assert restored.json()["review_status"] == "pending"
    (output_root / story_asset["relative_path"]).write_text("tampered", encoding="utf-8")
    corrupted = client.get(f"/api/v1/projects/{project_id}/story-package")
    assert corrupted.status_code == 409


def test_local_story_generation_does_not_overwrite_existing_scenes(client):
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Existing",
            "premise": "A guard hears a voice in the empty station.",
        },
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/scenes",
        json={"sequence_number": 1, "duration_seconds": 10},
    )
    response = client.post(
        f"/api/v1/projects/{project['id']}/generate-story",
        json={"target_duration_minutes": 5, "language": "hi"},
    )
    assert response.status_code == 409



def test_comfyui_visual_generation_and_import_require_story_approval(
    client, tmp_path, monkeypatch
):
    from unittest.mock import patch

    from test_story import _valid_package

    from horrorverse.story import StoryPackage

    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Visual test",
            "premise": "A guard hears a train at a closed station.",
            "language": "hi",
        },
    ).json()
    output_root = tmp_path / "outputs"
    workflow = tmp_path / "workflow.json"
    workflow.write_text("{}", encoding="utf-8")
    comfy_output = tmp_path / "comfy-output"
    (comfy_output / "horrorverse").mkdir(parents=True)
    (comfy_output / "horrorverse" / "frame.png").write_bytes(b"fake-image")
    monkeypatch.setattr("horrorverse.api.settings.output_dir", output_root)
    monkeypatch.setattr("horrorverse.api.settings.comfyui_output_dir", comfy_output)
    monkeypatch.setattr("horrorverse.api.settings.comfyui_workflow_path", workflow)

    class FakeOllama:
        def __init__(self, *, model, base_url, timeout_seconds=None):
            pass

        def generate_story_package(self, premise, target_minutes, *, language):
            return StoryPackage.model_validate(_valid_package())

    with patch("horrorverse.api.OllamaStoryProvider", FakeOllama):
        generated = client.post(
            f"/api/v1/projects/{project['id']}/generate-story",
            json={"target_duration_minutes": 10, "language": "hi"},
        )
    assert generated.status_code == 200
    scene = client.get(f"/api/v1/projects/{project['id']}/scenes").json()[0]
    queued = client.post(
        f"/api/v1/projects/{project['id']}/scenes/{scene['id']}/generate-visual"
    )
    assert queued.status_code == 409
    story_asset = next(
        asset for asset in client.get(f"/api/v1/projects/{project['id']}/assets").json()
        if asset["asset_type"] == "story_package"
    )
    approved = client.patch(
        f"/api/v1/projects/{project['id']}/assets/{story_asset['id']}/review",
        json={"approved": True, "reviewer": "Director"},
    )
    assert approved.status_code == 200

    class FakeGenerator:
        def __init__(self, client):
            pass

        def submit(self, *args, **kwargs):
            return "prompt-visual-123"

        def result(self, prompt_id):
            assert prompt_id == "prompt-visual-123"
            return {"images": [{
                "filename": "frame.png",
                "subfolder": "horrorverse",
                "type": "output",
            }]}

    with patch("horrorverse.api.FearVisualGenerator", FakeGenerator):
        queued = client.post(
            f"/api/v1/projects/{project['id']}/scenes/{scene['id']}/generate-visual"
        )
        assert queued.status_code == 200
        assert queued.json()["prompt_id"] == "prompt-visual-123"
        imported = client.post(
            f"/api/v1/projects/{project['id']}/scenes/{scene['id']}/import-fear-visual/prompt-visual-123"
        )
    assert imported.status_code == 201, imported.text
    assert imported.json()["metadata_json"]["review_status"] == "pending"
    preview = client.get(
        f"/api/v1/projects/{project['id']}/assets/{imported.json()['id']}/media"
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "image/png"
    assert preview.content == b"fake-image"


def test_project_export_route_serves_only_known_local_files(client, tmp_path, monkeypatch):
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
    assert response.headers["content-disposition"].startswith("inline;")
    assert client.get(
        f"/api/v1/projects/{project['id']}/exports/..%2F..%2F.env"
    ).status_code == 404
    assert client.get(
        f"/api/v1/projects/{project['id']}/exports/private.txt"
    ).status_code == 404


def test_story_generation_supports_relative_output_directory(client, tmp_path, monkeypatch):
    from test_story import _valid_package

    from horrorverse.api import settings

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "output_dir", Path("relative-outputs"))

    class FakeStoryProvider:
        def __init__(self, *, model, base_url, timeout_seconds=None):
            assert model == settings.ollama_model
            assert base_url == settings.ollama_base_url

        def generate_story_package(self, premise, duration, *, language):
            from horrorverse.story import StoryPackage

            assert duration == 5
            assert language == "hi"
            return StoryPackage.model_validate(_valid_package())

    monkeypatch.setattr("horrorverse.api.OllamaStoryProvider", FakeStoryProvider)
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "Relative storage test",
            "premise": "A night guard hears a train at a closed station.",
            "target_duration_minutes": 5,
        },
    ).json()

    generated = client.post(
        f"/api/v1/projects/{project['id']}/generate-story",
        json={"target_duration_minutes": 5, "language": "hi"},
    )
    assert generated.status_code == 200, generated.text

    restored = client.get(f"/api/v1/projects/{project['id']}/story-package")
    assert restored.status_code == 200, restored.text
    assert restored.json()["story_package"]["title"] == "The Last Train"
    assets = client.get(f"/api/v1/projects/{project['id']}/assets").json()
    story_asset = next(item for item in assets if item["asset_type"] == "story_package")
    stored = Path("relative-outputs") / story_asset["relative_path"]
    assert stored.is_file()
    assert stored.read_text(encoding="utf-8").startswith("{")
    assert Path(story_asset["relative_path"]).name.startswith("story-package-")