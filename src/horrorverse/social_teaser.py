"""Render cliffhanger-first vertical teasers from approved project imagery."""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.asset_pipeline import AssetPipelineError, _safe_child, ensure_story_approved
from horrorverse.ffmpeg import FFmpegRenderer, RenderResult, RenderScene
from horrorverse.models import AssetRecord, SceneRecord
from horrorverse.narration_assets import approved_narration_path
from horrorverse.story import StoryPackage


def build_social_teaser_timeline(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
    story: StoryPackage,
    max_duration_seconds: int = 30,
) -> list[RenderScene]:
    """Select approved pre-payoff frames and cap the teaser at the requested duration."""
    if not 15 <= max_duration_seconds <= 60:
        raise ValueError("Social teaser duration must be between 15 and 60 seconds")
    ensure_story_approved(db, project_id)

    payoff_scenes = {
        beat.payoff_scene for beat in story.narrative_quality.suspense_beats
    }
    scene_rows = list(
        db.scalars(
            select(SceneRecord)
            .where(SceneRecord.project_id == project_id)
            .order_by(SceneRecord.sequence_number)
        ).all()
    )
    if not scene_rows:
        raise AssetPipelineError("Project has no scenes for a social teaser")

    if payoff_scenes:
        first_payoff = min(payoff_scenes)
        eligible = [
            scene for scene in scene_rows
            if scene.sequence_number not in payoff_scenes
            and scene.sequence_number < first_payoff
        ]
    else:
        # Without an explicit suspense map, protect the final scene from spoilers.
        eligible = scene_rows[:-1]

    timeline: list[RenderScene] = []
    remaining = float(max_duration_seconds)
    # Reserve a small slot for each later eligible scene. Without this reserve,
    # a long opening scene can consume the entire teaser budget and make a
    # multi-scene teaser impossible. The 3-second floor preserves the existing
    # short-scene [12, 3] behavior while guaranteeing two slots when possible.
    minimum_scene_seconds = 3.0
    for index, scene in enumerate(eligible):
        scenes_after = len(eligible) - index - 1
        if remaining <= 0:
            break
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
        digest = hashlib.sha256(media_path.read_bytes()).hexdigest()
        if digest != approved.checksum:
            raise AssetPipelineError(
                f"Approved asset checksum mismatch for scene {scene.sequence_number}"
            )
        reserve = min(
            minimum_scene_seconds * scenes_after,
            max(0.0, remaining - minimum_scene_seconds),
        )
        available = max(0.0, remaining - reserve)
        duration = min(float(scene.duration_seconds), available)
        if duration <= 0:
            break
        timeline.append(RenderScene(media_path, duration))
        remaining -= duration

    if len(timeline) < 2:
        raise AssetPipelineError(
            "At least two approved pre-payoff scene frames are required for a teaser"
        )
    return timeline


def write_social_teaser_captions(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
    output_path: Path,
    story: StoryPackage,
    max_duration_seconds: int = 30,
    caption_translator: Callable[[list[str]], list[str]] | None = None,
) -> Path:
    """Write timed English captions for the approved, spoiler-safe Hindi narration."""
    from horrorverse.multilingual import SubtitleCue, write_srt

    # Reuse the timeline builder so captions cannot be produced for unapproved frames.
    timeline = build_social_teaser_timeline(
        db,
        project_id=project_id,
        asset_root=asset_root,
        story=story,
        max_duration_seconds=max_duration_seconds,
    )
    payoff_scenes = {
        beat.payoff_scene for beat in story.narrative_quality.suspense_beats
    }
    scene_rows = list(
        db.scalars(
            select(SceneRecord)
            .where(SceneRecord.project_id == project_id)
            .order_by(SceneRecord.sequence_number)
        ).all()
    )
    if payoff_scenes:
        first_payoff = min(payoff_scenes)
        eligible = [
            scene for scene in scene_rows
            if scene.sequence_number not in payoff_scenes
            and scene.sequence_number < first_payoff
        ]
    else:
        eligible = scene_rows[:-1]

    story_scenes = {scene.scene_number: scene for scene in story.scenes}
    source_cues: list[tuple[float, float, str]] = []
    elapsed = 0.0
    for scene, rendered in zip(eligible, timeline, strict=False):
        story_scene = story_scenes.get(scene.sequence_number)
        text = story_scene.narration.strip() if story_scene is not None else ""
        if text:
            caption_text = text[:180].rstrip() + ("…" if len(text) > 180 else "")
            source_cues.append(
                (elapsed, elapsed + rendered.duration_seconds, caption_text)
            )
        elapsed += rendered.duration_seconds
    if not source_cues:
        raise AssetPipelineError("No narration text is available for teaser captions")
    if caption_translator is None:
        raise AssetPipelineError("English caption translation is required for teaser rendering")
    translations = caption_translator([item[2] for item in source_cues])
    if len(translations) != len(source_cues):
        raise AssetPipelineError("English caption translation count does not match narration")
    if any(
        not isinstance(item, str)
        or not item.strip()
        or any("\u0900" <= char <= "\u097f" for char in item)
        for item in translations
    ):
        raise AssetPipelineError("Teaser captions must be non-empty English text without Devanagari")
    cues = [
        SubtitleCue(start_seconds=start, end_seconds=end, text=translated.strip())
        for (start, end, _), translated in zip(source_cues, translations, strict=True)
    ]
    teaser_end = elapsed
    final_card_seconds = min(3.0, teaser_end / 4)
    final_card_start = teaser_end - final_card_seconds
    cues = [cue for cue in cues if cue.start_seconds < final_card_start]
    if cues and cues[-1].end_seconds > final_card_start:
        last_cue = cues[-1]
        cues[-1] = SubtitleCue(
            start_seconds=last_cue.start_seconds,
            end_seconds=final_card_start,
            text=last_cue.text,
        )
    cues.append(
        SubtitleCue(
            start_seconds=final_card_start,
            end_seconds=teaser_end,
            text="Watch the full story on YouTube",
        )
    )
    return write_srt(cues, output_path)


def render_social_teaser(
    db: Session,
    *,
    project_id: int,
    asset_root: Path,
    output_path: Path,
    story: StoryPackage,
    max_duration_seconds: int = 30,
    fps: int = 30,
    renderer: FFmpegRenderer | None = None,
    subtitle_path: Path | None = None,
) -> RenderResult:
    """Render a 9:16 teaser without including mapped suspense payoff scenes."""
    timeline = build_social_teaser_timeline(
        db,
        project_id=project_id,
        asset_root=asset_root,
        story=story,
        max_duration_seconds=max_duration_seconds,
    )
    narration_path = approved_narration_path(
        db, project_id=project_id, asset_root=asset_root
    )
    return (renderer or FFmpegRenderer()).render_vertical_teaser(
        timeline,
        output_path,
        fps=fps,
        subtitle_path=subtitle_path,
        narration_track=narration_path,
    )
