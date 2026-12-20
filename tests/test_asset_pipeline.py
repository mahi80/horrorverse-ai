import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from horrorverse.asset_pipeline import (
    AssetPipelineError,
    approved_scene_timeline,
    import_comfyui_image,
    review_asset,
)
from horrorverse.models import AssetRecord, Base, ProjectRecord, SceneRecord


@pytest.fixture()
def asset_db(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        project = ProjectRecord(title="Fear Test", premise="A station is haunted at night.")
        session.add(project)
        session.commit()
        scene = SceneRecord(
            project_id=project.id,
            sequence_number=1,
            duration_seconds=12,
            visual_prompt="An empty station platform.",
        )
        session.add(scene)
        session.commit()
        yield session, project.id, scene.id, tmp_path
    engine.dispose()


def _import(session, project_id, scene_id, root, output, filename="fear.png"):
    return import_comfyui_image(
        session,
        project_id=project_id,
        scene_id=scene_id,
        filename=filename,
        subfolder="horrorverse",
        source_type="output",
        prompt_id="prompt-123",
        comfyui_output_dir=output,
        asset_root=root,
        generation_metadata={"seed": 123},
    )


def test_import_creates_managed_immutable_version_pending_review(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    (output / "horrorverse").mkdir(parents=True)
    (output / "horrorverse" / "fear.png").write_bytes(b"fake-png-bytes")
    first = _import(session, project_id, scene_id, root / "managed", output)
    second = _import(session, project_id, scene_id, root / "managed", output)
    assert first.metadata_json["review_status"] == "pending"
    assert first.metadata_json["version"] == 1
    assert second.metadata_json["version"] == 2
    assert first.relative_path != second.relative_path
    assert (root / "managed" / first.relative_path).read_bytes() == b"fake-png-bytes"
    assert first.checksum == second.checksum


def test_import_rejects_traversal_wrong_type_and_unknown_scene(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    output.mkdir()
    with pytest.raises(AssetPipelineError, match="escapes"):
        import_comfyui_image(
            session,
            project_id=project_id,
            scene_id=scene_id,
            filename="outside.png",
            subfolder="../",
            source_type="output",
            prompt_id="prompt-123",
            comfyui_output_dir=output,
            asset_root=root / "managed",
        )
    with pytest.raises(AssetPipelineError, match="Only ComfyUI output"):
        import_comfyui_image(
            session,
            project_id=project_id,
            scene_id=scene_id,
            filename="fear.png",
            subfolder="",
            source_type="temp",
            prompt_id="prompt-123",
            comfyui_output_dir=output,
            asset_root=root / "managed",
        )
    with pytest.raises(AssetPipelineError, match="Scene not found"):
        import_comfyui_image(
            session,
            project_id=project_id,
            scene_id=999,
            filename="fear.png",
            subfolder="",
            source_type="output",
            prompt_id="prompt-123",
            comfyui_output_dir=output,
            asset_root=root / "managed",
        )


def test_review_gate_and_approved_timeline(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    (output / "horrorverse").mkdir(parents=True)
    (output / "horrorverse" / "fear.png").write_bytes(b"image-data")
    asset = _import(session, project_id, scene_id, root / "managed", output)
    with pytest.raises(AssetPipelineError, match="no approved"):
        approved_scene_timeline(session, project_id=project_id, asset_root=root / "managed")
    approved = review_asset(
        session, asset, approved=True, reviewer="Director", notes="Continuity approved"
    )
    assert approved.metadata_json["review_status"] == "approved"
    timeline = approved_scene_timeline(
        session, project_id=project_id, asset_root=root / "managed"
    )
    assert len(timeline) == 1
    assert timeline[0].duration_seconds == 12
    assert timeline[0].media_path.is_file()
    with pytest.raises(AssetPipelineError, match="Only pending or rejected"):
        review_asset(session, approved, approved=False, reviewer="Director")


def test_rejected_frame_can_be_replaced_and_reapproved(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    (output / "horrorverse").mkdir(parents=True)
    (output / "horrorverse" / "fear.png").write_bytes(b"first")
    first = _import(session, project_id, scene_id, root / "managed", output)
    review_asset(session, first, approved=False, reviewer="Director", notes="Wrong face")
    (output / "horrorverse" / "fear.png").write_bytes(b"second")
    second = _import(session, project_id, scene_id, root / "managed", output)
    assert second.metadata_json["version"] == 2
    review_asset(session, second, approved=True, reviewer="Director")
    timeline = approved_scene_timeline(
        session, project_id=project_id, asset_root=root / "managed"
    )
    assert timeline[0].media_path.read_bytes() == b"second"



def test_timeline_rejects_modified_approved_asset(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    (output / "horrorverse").mkdir(parents=True)
    (output / "horrorverse" / "fear.png").write_bytes(b"original")
    asset = _import(session, project_id, scene_id, root / "managed", output)
    review_asset(session, asset, approved=True, reviewer="Director")
    stored = root / "managed" / asset.relative_path
    stored.write_bytes(b"modified after approval")
    with pytest.raises(AssetPipelineError, match="checksum mismatch"):
        approved_scene_timeline(
            session, project_id=project_id, asset_root=root / "managed"
        )



def test_story_package_approval_gates_visual_asset_import(asset_db):
    session, project_id, scene_id, root = asset_db
    output = root / "comfy-output"
    (output / "horrorverse").mkdir(parents=True)
    (output / "horrorverse" / "fear.png").write_bytes(b"fake-image")
    story_asset = AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="story_package",
        relative_path="story/story-package.json",
        checksum="story-checksum",
        metadata_json={"review_status": "pending"},
    )
    session.add(story_asset)
    session.commit()
    with pytest.raises(AssetPipelineError, match="(?i)latest story package must be approved"):
        _import(session, project_id, scene_id, root / "managed", output)
    review_asset(session, story_asset, approved=True, reviewer="Director")
    imported = _import(session, project_id, scene_id, root / "managed", output)
    assert imported.metadata_json["review_status"] == "pending"



def test_newest_story_package_must_be_approved_even_if_older_package_was_approved(asset_db):
    session, project_id, _scene_id, _root = asset_db
    older = AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="story_package",
        relative_path="story/story-v1.json",
        checksum="old-checksum",
        metadata_json={"review_status": "approved"},
    )
    newer = AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="story_package",
        relative_path="story/story-v2.json",
        checksum="new-checksum",
        metadata_json={"review_status": "pending"},
    )
    session.add_all([older, newer])
    session.commit()

    with pytest.raises(AssetPipelineError, match="(?i)latest story package must be approved"):
        from horrorverse.asset_pipeline import ensure_story_approved

        ensure_story_approved(session, project_id)

    review_asset(session, newer, approved=True, reviewer="Director")
    from horrorverse.asset_pipeline import ensure_story_approved

    ensure_story_approved(session, project_id)
