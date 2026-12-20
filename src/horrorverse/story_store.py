"""Safe persistence and retrieval of generated structured story packages."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.asset_pipeline import AssetPipelineError, _safe_child
from horrorverse.models import AssetRecord
from horrorverse.story import StoryPackage


def get_project_story_package(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
) -> tuple[StoryPackage, AssetRecord] | None:
    """Load the newest stored story package after verifying path and checksum."""
    asset = db.scalar(
        select(AssetRecord)
        .where(
            AssetRecord.project_id == project_id,
            AssetRecord.asset_type == "story_package",
        )
        .order_by(AssetRecord.id.desc())
    )
    if asset is None:
        return None
    path = _safe_child(asset_root, asset.relative_path)
    if not path.is_file():
        raise AssetPipelineError("Stored story package file is missing")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != asset.checksum:
        raise AssetPipelineError("Stored story package checksum mismatch")
    try:
        story = StoryPackage.model_validate(json.loads(content.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise AssetPipelineError("Stored story package is invalid") from exc
    return story, asset
