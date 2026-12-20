import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from horrorverse.api import app
from horrorverse.database import get_db
from horrorverse.models import Base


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
