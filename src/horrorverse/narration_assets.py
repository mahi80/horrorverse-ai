"""Project-scoped import and approval of locally generated narration tracks."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.asset_pipeline import AssetPipelineError, _safe_child
from horrorverse.models import AssetRecord

ALLOWED_AUDIO_SUFFIXES = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}
MAX_AUDIO_BYTES = 500 * 1024 * 1024


def import_narration_track(
    db: Session,
    *,
    project_id: int,
    source_path: Path,
    asset_root: Path,
    generation_metadata: dict | None = None,
    source_label: str = "local_piper",
) -> AssetRecord:
    """Copy a rendered narration mix into immutable, pending-review project storage."""
    source = source_path.expanduser().resolve()
    if not source.is_file():
        raise AssetPipelineError("Narration output file does not exist")
    if source.suffix.lower() not in ALLOWED_AUDIO_SUFFIXES:
        raise AssetPipelineError("Unsupported narration audio format")
    if source.stat().st_size == 0 or source.stat().st_size > MAX_AUDIO_BYTES:
        raise AssetPipelineError("Narration audio must be between 1 byte and 500 MB")

    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    existing = list(
        db.scalars(
            select(AssetRecord).where(
                AssetRecord.project_id == project_id,
                AssetRecord.asset_type == "narration_track",
            )
        ).all()
    )
    version = max(
        (int(item.metadata_json.get("version", 0)) for item in existing),
        default=0,
    ) + 1
    project_dir = (asset_root / "projects" / str(project_id) / "assets").resolve()
    project_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"narration-v{version:03d}-{uuid4().hex[:8]}{source.suffix.lower()}"
    destination = project_dir / stored_name
    shutil.copy2(source, destination)
    relative_path = destination.relative_to(asset_root.resolve()).as_posix()
    asset = AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="narration_track",
        relative_path=relative_path,
        checksum=digest,
        metadata_json={
            "version": version,
            "review_status": "pending",
            "reviewer": None,
            "review_notes": None,
            "source": source_label,
            "sha256": digest,
            "generation": generation_metadata or {},
        },
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def approved_narration_path(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
) -> Path | None:
    """Return the latest approved narration; fail closed if pending versions exist."""
    assets = list(
        db.scalars(
            select(AssetRecord)
            .where(
                AssetRecord.project_id == project_id,
                AssetRecord.asset_type == "narration_track",
            )
            .order_by(AssetRecord.id.desc())
        ).all()
    )
    if not assets:
        return None
    approved = next(
        (
            asset for asset in assets
            if asset.metadata_json.get("review_status") == "approved"
        ),
        None,
    )
    if approved is None:
        raise AssetPipelineError("Narration track exists but none has been approved")
    media_path = _safe_child(asset_root, approved.relative_path)
    if not media_path.is_file():
        raise AssetPipelineError("Approved narration file is missing")
    digest = hashlib.sha256(media_path.read_bytes()).hexdigest()
    if digest != approved.checksum:
        raise AssetPipelineError("Approved narration checksum mismatch")
    return media_path
