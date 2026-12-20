"""Safe ComfyUI output ingestion, immutable asset versions and review gates."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.models import AssetRecord, SceneRecord

ALLOWED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MAX_IMAGE_BYTES = 50 * 1024 * 1024


class AssetPipelineError(ValueError):
    """Raised when a generated asset cannot be safely imported or approved."""


def _safe_child(root: Path, relative: str) -> Path:
    if not relative or Path(relative).is_absolute():
        raise AssetPipelineError("A relative ComfyUI output path is required")
    candidate = (root / relative).resolve()
    resolved_root = root.resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise AssetPipelineError("Asset path escapes the configured output directory")
    return candidate


def ensure_story_approved(db: Session, project_id: int) -> None:
    """Require explicit approval when a generated story package is present."""
    latest_story = db.scalar(
        select(AssetRecord)
        .where(
            AssetRecord.project_id == project_id,
            AssetRecord.asset_type == "story_package",
        )
        .order_by(AssetRecord.id.desc())
        .limit(1)
    )
    if latest_story and latest_story.metadata_json.get("review_status") != "approved":
        raise AssetPipelineError(
            "Story package must be approved; latest story package must be approved "
            "before visual production"
        )


def import_comfyui_image(
    db: Session,
    *,
    project_id: int,
    scene_id: int,
    filename: str,
    subfolder: str,
    source_type: str,
    prompt_id: str,
    comfyui_output_dir: Path,
    asset_root: Path,
    generation_metadata: dict | None = None,
) -> AssetRecord:
    """Copy one ComfyUI output into managed storage and persist a pending version."""
    ensure_story_approved(db, project_id)
    if source_type != "output":
        raise AssetPipelineError("Only ComfyUI output images can be imported")
    if Path(filename).name != filename or filename in {".", ".."}:
        raise AssetPipelineError("Invalid image filename")
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_SUFFIXES:
        raise AssetPipelineError("Unsupported image format")
    if not prompt_id or len(prompt_id) > 128 or "/" in prompt_id or ".." in prompt_id:
        raise AssetPipelineError("Invalid ComfyUI prompt ID")
    scene = db.scalar(
        select(SceneRecord).where(
            SceneRecord.id == scene_id,
            SceneRecord.project_id == project_id,
        )
    )
    if scene is None:
        raise AssetPipelineError("Scene not found in this project")
    relative_source = str(Path(subfolder) / filename) if subfolder else filename
    source = _safe_child(comfyui_output_dir, relative_source)
    if not source.is_file():
        raise AssetPipelineError("ComfyUI output image does not exist")
    if source.stat().st_size > MAX_IMAGE_BYTES:
        raise AssetPipelineError("Image exceeds the 50 MB import limit")
    if source.stat().st_size == 0:
        raise AssetPipelineError("Image file is empty")

    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    existing = list(
        db.scalars(
            select(AssetRecord).where(
                AssetRecord.project_id == project_id,
                AssetRecord.scene_id == scene_id,
                AssetRecord.asset_type == "fear_frame",
            )
        ).all()
    )
    version = max(
        (int(item.metadata_json.get("version", 0)) for item in existing),
        default=0,
    ) + 1
    project_dir = (asset_root / "projects" / str(project_id) / "assets").resolve()
    project_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"scene-{scene.sequence_number:03d}-fear-v{version:03d}-{uuid4().hex[:8]}{suffix}"
    destination = project_dir / stored_name
    shutil.copy2(source, destination)
    relative_path = destination.relative_to(asset_root.resolve()).as_posix()
    metadata = {
        "version": version,
        "review_status": "pending",
        "reviewer": None,
        "review_notes": None,
        "source": "comfyui",
        "comfyui_prompt_id": prompt_id,
        "source_filename": filename,
        "source_subfolder": subfolder,
        "sha256": digest,
        "generation": generation_metadata or {},
    }
    asset = AssetRecord(
        project_id=project_id,
        scene_id=scene_id,
        asset_type="fear_frame",
        relative_path=relative_path,
        checksum=digest,
        metadata_json=metadata,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def review_asset(
    db: Session,
    asset: AssetRecord,
    *,
    approved: bool,
    reviewer: str,
    notes: str = "",
) -> AssetRecord:
    if asset.asset_type not in {"fear_frame", "narration_track", "story_package"}:
        raise AssetPipelineError("Asset type does not support this review workflow")
    if not reviewer.strip() or len(reviewer) > 120:
        raise AssetPipelineError("A reviewer name is required")
    metadata = dict(asset.metadata_json or {})
    if metadata.get("review_status") not in {"pending", "rejected"}:
        raise AssetPipelineError("Only pending or rejected assets can be reviewed")
    metadata.update({
        "review_status": "approved" if approved else "rejected",
        "reviewer": reviewer.strip(),
        "review_notes": notes[:1000],
    })
    asset.metadata_json = metadata
    db.commit()
    db.refresh(asset)
    return asset


def approved_scene_timeline(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
):
    """Build ordered FFmpeg RenderScene inputs from latest approved scene frames."""
    from horrorverse.ffmpeg import RenderScene

    ensure_story_approved(db, project_id)
    scenes = list(
        db.scalars(
            select(SceneRecord)
            .where(SceneRecord.project_id == project_id)
            .order_by(SceneRecord.sequence_number)
        ).all()
    )
    result = []
    for scene in scenes:
        candidates = list(
            db.scalars(
                select(AssetRecord)
                .where(
                    AssetRecord.project_id == project_id,
                    AssetRecord.scene_id == scene.id,
                    AssetRecord.asset_type == "fear_frame",
                )
                .order_by(AssetRecord.id.desc())
            ).all()
        )
        approved = next(
            (
                asset for asset in candidates
                if asset.metadata_json.get("review_status") == "approved"
            ),
            None,
        )
        if approved is None:
            raise AssetPipelineError(
                f"Scene {scene.sequence_number} has no approved fear frame"
            )
        media_path = _safe_child(asset_root, approved.relative_path)
        if not media_path.is_file():
            raise AssetPipelineError(
                f"Approved asset file is missing for scene {scene.sequence_number}"
            )
        actual_checksum = hashlib.sha256(media_path.read_bytes()).hexdigest()
        if actual_checksum != approved.checksum:
            raise AssetPipelineError(
                f"Approved asset checksum mismatch for scene {scene.sequence_number}"
            )
        result.append(RenderScene(media_path, scene.duration_seconds))
    if not result:
        raise AssetPipelineError("Project has no scenes to render")
    return result
