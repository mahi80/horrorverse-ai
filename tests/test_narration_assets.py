import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from horrorverse.asset_pipeline import AssetPipelineError, review_asset
from horrorverse.models import AssetRecord, Base, ProjectRecord
from horrorverse.narration_assets import approved_narration_path, import_narration_track


@pytest.fixture()
def narration_db(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        project = ProjectRecord(title="Narration", premise="A night guard hears a train.")
        session.add(project)
        session.commit()
        yield session, project.id, tmp_path
    engine.dispose()


def test_narration_track_import_is_pending_and_immutable(narration_db):
    session, project_id, root = narration_db
    source = root / "narration.m4a"
    source.write_bytes(b"audio-content")
    asset = import_narration_track(
        session, project_id=project_id, source_path=source, asset_root=root / "managed"
    )
    assert asset.asset_type == "narration_track"
    assert asset.metadata_json["review_status"] == "pending"
    assert asset.checksum == hashlib.sha256(source.read_bytes()).hexdigest()
    assert (root / "managed" / asset.relative_path).read_bytes() == source.read_bytes()


def test_only_approved_unchanged_narration_can_be_used(narration_db):
    session, project_id, root = narration_db
    source = root / "narration.wav"
    source.write_bytes(b"audio-content")
    asset = import_narration_track(
        session, project_id=project_id, source_path=source, asset_root=root / "managed"
    )
    with pytest.raises(AssetPipelineError, match="none has been approved"):
        approved_narration_path(session, project_id=project_id, asset_root=root / "managed")
    review_asset(session, asset, approved=True, reviewer="Director")
    path = approved_narration_path(
        session, project_id=project_id, asset_root=root / "managed"
    )
    assert path is not None and path.is_file()
    path.write_bytes(b"changed")
    with pytest.raises(AssetPipelineError, match="checksum mismatch"):
        approved_narration_path(
            session, project_id=project_id, asset_root=root / "managed"
        )


def test_no_narration_asset_is_optional(narration_db):
    session, project_id, root = narration_db
    assert approved_narration_path(
        session, project_id=project_id, asset_root=root / "managed"
    ) is None
