import hashlib
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from horrorverse import repository
from horrorverse.asset_pipeline import (
    AssetPipelineError,
    _safe_child,
    approved_scene_timeline,
    ensure_story_approved,
    import_comfyui_image,
    review_asset,
)
from horrorverse.comfyui import ComfyUIClient, ComfyUIError
from horrorverse.config import settings
from horrorverse.database import check_database_connection, get_db
from horrorverse.fear_engine import MobilePlaybackControls, mobile_playback_config
from horrorverse.fear_visuals import (
    FearVisualError,
    FearVisualGenerator,
    default_scene_visual_beat,
)
from horrorverse.ffmpeg import FFmpegRenderer, RenderError
from horrorverse.models import AssetRecord, CharacterRecord, ProjectRecord, SceneRecord
from horrorverse.narration import NarrationError, render_story_narration
from horrorverse.narration_assets import approved_narration_path, import_narration_track
from horrorverse.ollama import OllamaError, OllamaStoryProvider
from horrorverse.schemas import (
    ApprovedRenderRequest,
    AssetRead,
    AssetReviewRequest,
    CharacterCreate,
    CharacterRead,
    CharacterUpdate,
    ComfyUIAssetImport,
    CreateProjectRequest,
    ProjectRead,
    ProjectUpdate,
    RenderJobCreate,
    RenderJobRead,
    RenderJobUpdate,
    SceneCreate,
    SceneRead,
    SceneUpdate,
    SocialCampaignPreviewRequest,
    SocialTeaserRenderRequest,
    SpeechPreviewRequest,
    StoryGenerateRequest,
    StoryNarrationRequest,
)
from horrorverse.social_campaign import build_social_campaign
from horrorverse.social_teaser import render_social_teaser, write_social_teaser_captions
from horrorverse.story import StoryPackage
from horrorverse.story_store import get_project_story_package
from horrorverse.tts import MayaTTSProvider, PiperTTSProvider, TTSError

app = FastAPI(title=settings.app_name, version="0.2.0")

DbSession = Annotated[Session, Depends(get_db)]


def _require_project(db: Session, project_id: int) -> ProjectRecord:
    project = repository.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _validate_story_matches_project(db: Session, project_id: int, story: StoryPackage) -> None:
    stored_scenes = repository.list_scenes(db, project_id)
    story_order = [scene.scene_number for scene in story.scenes]
    stored_order = [scene.sequence_number for scene in stored_scenes]
    if story_order != stored_order:
        raise ValueError("Story package scenes must match the project's saved scene sequence")
    if any(
        story_scene.duration_seconds != stored_scene.duration_seconds
        for story_scene, stored_scene in zip(story.scenes, stored_scenes, strict=True)
    ):
        raise ValueError("Story package scene durations must match the project's saved timeline")


@app.get("/", include_in_schema=False)
def studio_home():
    """Serve the local-first studio dashboard."""
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "horrorverse-ai"}


@app.get("/health/database")
def database_health() -> dict[str, str]:
    connected = check_database_connection()
    return {"status": "ok" if connected else "unavailable", "database": "postgresql"}


@app.get("/api/v1/capabilities")
def capabilities() -> dict:
    return {
        "story_pipeline": {
            "local_ollama_generation": "available_when_configured",
            "story_package_review": "approval_gated",
        },
        "image_generation": {
            "local_comfyui_queue": "available_when_configured",
            "visual_asset_review": "approval_gated",
        },
        "image_to_video": "adapter-ready",
        "voice_and_sound": {
            "local_piper_preview": "available_when_configured",
            "local_maya_preview": "available_when_configured",
            "scene_narration": "approval_gated",
            "dialogue_casting": "not_implemented",
        },
        "social_exports": {
            "campaign_copy": "available",
            "vertical_teaser": "available_with_approved_assets",
            "platform_specific_variants": "not_implemented",
        },
        "publishing": {
            "youtube": "not_connected",
            "instagram": "not_connected",
            "facebook": "not_connected",
        },
        "note": "OAuth and platform uploads are not implemented; nothing is published automatically.",
    }


@app.get("/api/v1/diagnostics/local-runtime")
def local_runtime_diagnostics() -> dict:
    """Report local provider readiness without downloading models or exposing paths."""
    import shutil

    ollama = {
        "status": "offline",
        "configured_model_available": False,
        "cached_models": [],
    }
    try:
        provider = OllamaStoryProvider(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            timeout_seconds=5,
        )
        models = provider.list_models()
        ollama.update(
            status="ready" if settings.ollama_model in models else "model_missing",
            configured_model_available=settings.ollama_model in models,
            cached_models=models,
        )
    except OllamaError:
        ollama["status"] = "offline"

    comfyui = {
        "status": "offline",
        "workflow_configured": settings.comfyui_workflow_path is not None,
        "workflow_file_exists": bool(
            settings.comfyui_workflow_path
            and settings.comfyui_workflow_path.expanduser().is_file()
        ),
    }
    try:
        if ComfyUIClient(settings.comfyui_base_url, timeout_seconds=3).health():
            comfyui["status"] = "ready"
    except (ComfyUIError, OSError, ValueError):
        pass

    piper = {
        "status": "not_configured",
        "executable_available": shutil.which(settings.piper_executable) is not None,
        "voice_model_configured": settings.piper_model_path is not None,
        "voice_model_files_available": False,
    }
    if settings.piper_model_path is not None:
        try:
            piper_provider = PiperTTSProvider(
                settings.piper_model_path,
                executable=settings.piper_executable,
            )
            piper["voice_model_files_available"] = (
                settings.piper_model_path.expanduser().is_file()
                and Path(f"{settings.piper_model_path}.json").is_file()
            )
            if piper_provider.available():
                piper["status"] = "ready"
            elif not piper["executable_available"]:
                piper["status"] = "executable_missing"
            else:
                piper["status"] = "voice_model_missing"
        except (OSError, ValueError):
            piper["status"] = "configuration_invalid"

    maya = {
        "status": "not_configured",
        "python_configured": bool(settings.maya_python_executable),
        "python_executable_available": False,
        "worker_script_available": False,
        "model_id": settings.maya_model_id,
        "default_voice": settings.maya_default_voice,
    }
    if settings.maya_python_executable:
        try:
            maya_provider = MayaTTSProvider(
                settings.maya_python_executable,
                voice=settings.maya_default_voice,
                model_id=settings.maya_model_id,
                language=settings.maya_language,
                worker_script=settings.maya_worker_script,
                max_seats=settings.maya_max_seats,
                timeout_seconds=settings.maya_timeout_seconds,
            )
            maya["python_executable_available"] = (
                shutil.which(settings.maya_python_executable) is not None
            )
            maya["worker_script_available"] = maya_provider.worker_script.is_file()
            if maya_provider.available():
                maya["status"] = "ready"
            elif not maya["python_executable_available"]:
                maya["status"] = "python_missing"
            else:
                maya["status"] = "worker_script_missing"
        except (OSError, ValueError):
            maya["status"] = "configuration_invalid"

    return {
        "ollama": ollama,
        "comfyui": comfyui,
        "piper": piper,
        "maya": maya,
        "selected_tts_provider": settings.tts_provider.strip().lower(),
        "media_tools": {
            "ffmpeg_available": shutil.which("ffmpeg") is not None,
            "ffprobe_available": shutil.which("ffprobe") is not None,
        },
        "api_bind_host": settings.host,
        "note": (
            "Readiness checks only; no model downloads, inference, media generation, "
            "or filesystem writes are performed."
        ),
    }


@app.post("/api/v1/projects/preview")
def preview_project(request: CreateProjectRequest) -> dict:
    """Validate project intent without invoking paid or GPU model workloads."""
    return {
        "title": request.title,
        "premise": request.premise,
        "target_platforms": request.target_platforms,
        "visual_style": request.visual_style,
        "status": "draft",
    }


@app.post("/api/v1/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: CreateProjectRequest, db: DbSession):
    return repository.create_project(db, payload)


@app.get("/api/v1/projects", response_model=list[ProjectRead])
def list_projects(db: DbSession):
    return repository.list_projects(db)


@app.get("/api/v1/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: DbSession):
    return _require_project(db, project_id)


@app.patch("/api/v1/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, payload: ProjectUpdate, db: DbSession):
    project = _require_project(db, project_id)
    return repository.update_project(db, project, payload)


@app.delete("/api/v1/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbSession):
    project = _require_project(db, project_id)
    repository.delete_project(db, project)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/v1/projects/{project_id}/characters",
    response_model=CharacterRead,
    status_code=status.HTTP_201_CREATED,
)
def create_character(project_id: int, payload: CharacterCreate, db: DbSession):
    _require_project(db, project_id)
    return repository.create_character(db, project_id, payload)


@app.get("/api/v1/projects/{project_id}/characters", response_model=list[CharacterRead])
def list_characters(project_id: int, db: DbSession):
    _require_project(db, project_id)
    return repository.list_characters(db, project_id)


@app.post(
    "/api/v1/projects/{project_id}/scenes",
    response_model=SceneRead,
    status_code=status.HTTP_201_CREATED,
)
def create_scene(project_id: int, payload: SceneCreate, db: DbSession):
    _require_project(db, project_id)
    return repository.create_scene(db, project_id, payload)


@app.get("/api/v1/projects/{project_id}/scenes", response_model=list[SceneRead])
def list_scenes(project_id: int, db: DbSession):
    _require_project(db, project_id)
    return repository.list_scenes(db, project_id)


@app.patch(
    "/api/v1/projects/{project_id}/characters/{character_id}",
    response_model=CharacterRead,
)
def update_character(
    project_id: int, character_id: int, payload: CharacterUpdate, db: DbSession
):
    character = repository.get_character(db, project_id, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    return repository.update_character(db, character, payload)


@app.delete(
    "/api/v1/projects/{project_id}/characters/{character_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_character(project_id: int, character_id: int, db: DbSession):
    character = repository.get_character(db, project_id, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    repository.delete_character(db, character)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.patch("/api/v1/projects/{project_id}/scenes/{scene_id}", response_model=SceneRead)
def update_scene(project_id: int, scene_id: int, payload: SceneUpdate, db: DbSession):
    scene = repository.get_scene(db, project_id, scene_id)
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return repository.update_scene(db, scene, payload)


@app.delete("/api/v1/projects/{project_id}/scenes/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scene(project_id: int, scene_id: int, db: DbSession):
    scene = repository.get_scene(db, project_id, scene_id)
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    repository.delete_scene(db, scene)
    return Response(status_code=status.HTTP_204_NO_CONTENT)



@app.post(
    "/api/v1/projects/{project_id}/render-jobs",
    response_model=RenderJobRead,
    status_code=status.HTTP_201_CREATED,
)
def create_render_job(project_id: int, payload: RenderJobCreate, db: DbSession):
    _require_project(db, project_id)
    return repository.create_render_job(db, project_id, payload)


@app.get(
    "/api/v1/projects/{project_id}/render-jobs",
    response_model=list[RenderJobRead],
)
def list_render_jobs(project_id: int, db: DbSession):
    _require_project(db, project_id)
    return repository.list_render_jobs(db, project_id)


@app.get(
    "/api/v1/projects/{project_id}/render-jobs/{job_id}",
    response_model=RenderJobRead,
)
def get_render_job(project_id: int, job_id: int, db: DbSession):
    job = repository.get_render_job(db, project_id, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    return job


@app.patch(
    "/api/v1/projects/{project_id}/render-jobs/{job_id}",
    response_model=RenderJobRead,
)
def update_render_job(
    project_id: int, job_id: int, payload: RenderJobUpdate, db: DbSession
):
    job = repository.get_render_job(db, project_id, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    try:
        return repository.update_render_job(db, job, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/api/v1/playback/safety-defaults")
def playback_safety_defaults() -> dict:
    """Expose conservative mobile playback defaults; viewer preferences override."""
    return mobile_playback_config(MobilePlaybackControls())


@app.post("/api/v1/playback/preferences")
def playback_preferences(payload: MobilePlaybackControls) -> dict:
    """Validate and return viewer-selected mobile playback preferences."""
    return mobile_playback_config(payload)

@app.post(
    "/api/v1/projects/{project_id}/assets/import-comfyui",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
)
def import_comfyui_asset(
    project_id: int, payload: ComfyUIAssetImport, db: DbSession
):
    _require_project(db, project_id)
    try:
        return import_comfyui_image(
            db,
            project_id=project_id,
            scene_id=payload.scene_id,
            filename=payload.filename,
            subfolder=payload.subfolder,
            source_type=payload.source_type,
            prompt_id=payload.prompt_id,
            comfyui_output_dir=settings.comfyui_output_dir,
            asset_root=settings.output_dir,
            generation_metadata=payload.generation_metadata,
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/projects/{project_id}/scenes/{scene_id}/generate-visual")
def generate_scene_visual(project_id: int, scene_id: int, db: DbSession):
    """Queue a continuity-aware Fear Engine still image in local ComfyUI."""
    project = _require_project(db, project_id)
    if settings.comfyui_workflow_path is None:
        raise HTTPException(
            status_code=503,
            detail="Configure COMFYUI_WORKFLOW_PATH with an exported API-format workflow",
        )
    try:
        ensure_story_approved(db, project_id)
        stored = get_project_story_package(
            db, project_id=project_id, asset_root=settings.output_dir
        )
        if stored is None:
            raise HTTPException(
                status_code=409, detail="Generate and approve a story package first"
            )
        story, _asset = stored
        scene_record = repository.get_scene(db, project_id, scene_id)
        if scene_record is None:
            raise HTTPException(status_code=404, detail="Scene not found")
        story_scene = next(
            (
                scene for scene in story.scenes
                if scene.scene_number == scene_record.sequence_number
            ),
            None,
        )
        if story_scene is None:
            raise HTTPException(
                status_code=409, detail="Saved scene is not present in the story package"
            )
        fear_beat = next(
            (
                beat for beat in story.fear_profile.beats
                if beat.scene_number == story_scene.scene_number
            ),
            None,
        ) or default_scene_visual_beat(story_scene)
        prompt_id = FearVisualGenerator(
            ComfyUIClient(base_url=settings.comfyui_base_url)
        ).submit(
            settings.comfyui_workflow_path,
            fear_beat,
            story_scene,
            story.characters,
            visual_style=project.visual_style,
        )
    except HTTPException:
        raise
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (FearVisualError, ComfyUIError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "status": "queued",
        "project_id": project_id,
        "scene_id": scene_id,
        "prompt_id": prompt_id,
    }


@app.post(
    "/api/v1/projects/{project_id}/scenes/{scene_id}/import-fear-visual/{prompt_id}",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
)
def import_finished_fear_visual(
    project_id: int, scene_id: int, prompt_id: str, db: DbSession
):
    """Import the first completed ComfyUI image as a pending-review project asset."""
    _require_project(db, project_id)
    try:
        ensure_story_approved(db, project_id)
        result = FearVisualGenerator(
            ComfyUIClient(base_url=settings.comfyui_base_url)
        ).result(prompt_id)
        if not result["images"]:
            raise HTTPException(status_code=409, detail="ComfyUI job has no output image yet")
        image = result["images"][0]
        return import_comfyui_image(
            db,
            project_id=project_id,
            scene_id=scene_id,
            filename=image["filename"],
            subfolder=image["subfolder"],
            source_type=image["type"],
            prompt_id=prompt_id,
            comfyui_output_dir=settings.comfyui_output_dir,
            asset_root=settings.output_dir,
            generation_metadata={
                "workflow": (
                    settings.comfyui_workflow_path.name
                    if settings.comfyui_workflow_path
                    else None
                )
            },
        )
    except HTTPException:
        raise
    except (AssetPipelineError, FearVisualError, ComfyUIError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get(
    "/api/v1/projects/{project_id}/assets",
    response_model=list[AssetRead],
)
def list_project_assets(project_id: int, db: DbSession):
    _require_project(db, project_id)
    return repository.list_project_assets(db, project_id)


@app.get("/api/v1/projects/{project_id}/assets/{asset_id}/media")
def get_project_asset_media(
    project_id: int, asset_id: int, db: DbSession
):
    """Serve a project-scoped asset for in-browser human review."""
    _require_project(db, project_id)
    asset = repository.get_project_asset(db, project_id, asset_id)
    if asset is None or asset.asset_type not in {
        "fear_frame", "narration_track", "story_package"
    }:
        raise HTTPException(status_code=404, detail="Asset media not found")
    try:
        media_path = _safe_child(settings.output_dir, asset.relative_path)
    except AssetPipelineError as exc:
        raise HTTPException(status_code=404, detail="Asset media not found") from exc
    if not media_path.is_file():
        raise HTTPException(status_code=404, detail="Asset media not found")
    digest = hashlib.sha256(media_path.read_bytes()).hexdigest()
    if digest != asset.checksum:
        raise HTTPException(status_code=409, detail="Asset checksum mismatch")
    media_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".json": "application/json",
    }
    media_type = media_types.get(media_path.suffix.lower())
    if media_type is None:
        raise HTTPException(status_code=415, detail="Unsupported asset media type")
    return FileResponse(
        media_path,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{media_path.name}"'},
    )


@app.patch(
    "/api/v1/projects/{project_id}/assets/{asset_id}/review",
    response_model=AssetRead,
)
def review_project_asset(
    project_id: int,
    asset_id: int,
    payload: AssetReviewRequest,
    db: DbSession,
):
    asset = repository.get_project_asset(db, project_id, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    try:
        return review_asset(
            db,
            asset,
            approved=payload.approved,
            reviewer=payload.reviewer,
            notes=payload.notes,
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/projects/{project_id}/render-timeline")
def get_approved_render_timeline(project_id: int, db: DbSession):
    _require_project(db, project_id)
    try:
        scenes = approved_scene_timeline(
            db, project_id=project_id, asset_root=settings.output_dir
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return [
        {
            "scene_index": index,
            "media_path": scene.media_path.as_posix(),
            "duration_seconds": scene.duration_seconds,
        }
        for index, scene in enumerate(scenes, start=1)
    ]

@app.post("/api/v1/projects/{project_id}/render-approved")
def render_approved_project(
    project_id: int,
    payload: ApprovedRenderRequest,
    db: DbSession,
):
    _require_project(db, project_id)
    try:
        scenes = approved_scene_timeline(
            db, project_id=project_id, asset_root=settings.output_dir
        )
        output_path = (
            settings.output_dir
            / "projects"
            / str(project_id)
            / "exports"
            / "episode-master.mp4"
        )
        narration_path = approved_narration_path(
            db, project_id=project_id, asset_root=settings.output_dir
        )
        result = FFmpegRenderer().render(
            scenes,
            output_path,
            width=payload.width,
            height=payload.height,
            fps=payload.fps,
            fit_mode=payload.fit_mode,
            transition_seconds=payload.transition_seconds,
            narration_track=narration_path,
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (RenderError, ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "status": "rendered",
        "project_id": project_id,
        "output_path": result.output_path.as_posix(),
        "duration_seconds": result.duration_seconds,
        "width": result.width,
        "height": result.height,
    }

@app.get("/api/v1/projects/{project_id}/exports/{filename}")
def get_project_export(project_id: int, filename: str, db: DbSession):
    """Serve only known project export filenames from the local export directory."""
    _require_project(db, project_id)
    allowed = {"episode-master.mp4", "social-teaser.mp4", "social-teaser.en.srt"}
    if filename not in allowed or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Export not found")
    export_root = (
        settings.output_dir / "projects" / str(project_id) / "exports"
    ).resolve()
    export_path = (export_root / filename).resolve()
    if export_root not in export_path.parents or not export_path.is_file():
        raise HTTPException(status_code=404, detail="Export not found")
    media_type = "text/plain" if filename.endswith(".srt") else "video/mp4"
    return FileResponse(
        export_path,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@app.post("/api/v1/social-campaign/preview")
def preview_social_campaign(payload: SocialCampaignPreviewRequest):
    """Build platform-specific teaser scripts from an approved story package."""
    try:
        story = StoryPackage.model_validate(payload.story_package)
        campaign = build_social_campaign(
            story,
            payload.canonical_episode_url,
            hashtags=payload.hashtags,
        )
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return campaign.model_dump(mode="json")


@app.post("/api/v1/projects/{project_id}/render-social-teaser")
def render_project_social_teaser(
    project_id: int,
    payload: SocialTeaserRenderRequest,
    db: DbSession,
):
    """Render a 9:16 teaser from approved pre-payoff assets only."""
    _require_project(db, project_id)
    try:
        story = StoryPackage.model_validate(payload.story_package)
        _validate_story_matches_project(db, project_id, story)
        output_path = (
            settings.output_dir
            / "projects"
            / str(project_id)
            / "exports"
            / "social-teaser.mp4"
        )
        subtitle_path = output_path.with_suffix(".en.srt")
        caption_provider = OllamaStoryProvider(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            timeout_seconds=settings.ollama_timeout_seconds,
        )
        write_social_teaser_captions(
            db,
            project_id=project_id,
            asset_root=settings.output_dir,
            output_path=subtitle_path,
            story=story,
            max_duration_seconds=payload.max_duration_seconds,
            caption_translator=caption_provider.translate_captions_to_english,
        )
        result = render_social_teaser(
            db,
            project_id=project_id,
            asset_root=settings.output_dir,
            output_path=output_path,
            story=story,
            max_duration_seconds=payload.max_duration_seconds,
            fps=payload.fps,
            subtitle_path=subtitle_path,
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (ValidationError, RenderError, ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "status": "rendered",
        "project_id": project_id,
        "output_path": result.output_path.as_posix(),
        "duration_seconds": result.duration_seconds,
        "width": result.width,
        "height": result.height,
        "caption_language": "en",
        "subtitle_path": subtitle_path.as_posix(),
    }


@app.get("/api/v1/projects/{project_id}/story-package")
def get_project_story(project_id: int, db: DbSession):
    _require_project(db, project_id)
    try:
        stored = get_project_story_package(
            db, project_id=project_id, asset_root=settings.output_dir
        )
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if stored is None:
        raise HTTPException(status_code=404, detail="Story package not found")
    story, asset = stored
    return {
        "story_package": story.model_dump(mode="json"),
        "review_status": asset.metadata_json.get("review_status", "pending"),
    }


@app.post("/api/v1/projects/{project_id}/generate-story")
def generate_project_story(
    project_id: int,
    payload: StoryGenerateRequest,
    db: DbSession,
):
    """Generate a grounded structured episode locally and persist its story bible."""
    project = _require_project(db, project_id)
    if repository.list_scenes(db, project_id) or repository.list_characters(db, project_id):
        raise HTTPException(
            status_code=409,
            detail="This project already has scenes or characters; create a new project to regenerate the story safely",
        )
    try:
        story = OllamaStoryProvider(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            timeout_seconds=settings.ollama_timeout_seconds,
        ).generate_story_package(
            project.premise,
            payload.target_duration_minutes,
            language=payload.language,
        )
    except (OllamaError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    project.language = story.language
    project.target_duration_minutes = payload.target_duration_minutes
    db.add_all(
        [
            CharacterRecord(
                project_id=project_id,
                name=character.name,
                description=character.description,
                visual_reference={
                    "visual_traits": character.visual_traits,
                    "role": character.role,
                },
            )
            for character in story.characters
        ]
    )
    db.add_all(
        [
            SceneRecord(
                project_id=project_id,
                sequence_number=scene.scene_number,
                narration=scene.narration,
                visual_prompt=scene.visual_prompt,
                duration_seconds=scene.duration_seconds,
                sound_notes=scene.sound_notes,
            )
            for scene in story.scenes
        ]
    )

    story_root = settings.output_dir.resolve()
    story_dir = story_root / "projects" / str(project_id) / "story"
    story_dir.mkdir(parents=True, exist_ok=True)
    story_path = story_dir / f"story-package-{uuid4().hex}.json"
    serialized = story.model_dump_json(indent=2)
    story_path.write_text(serialized, encoding="utf-8")
    db.add(AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="story_package",
        relative_path=story_path.relative_to(story_root).as_posix(),
        checksum=hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
        metadata_json={
            "review_status": "pending",
            "model": settings.ollama_model,
            "language": story.language,
            "fictional_content": True,
        },
    ))
    try:
        db.commit()
    except Exception:
        db.rollback()
        story_path.unlink(missing_ok=True)
        raise
    return story.model_dump(mode="json")


def _selected_tts_provider_name() -> str:
    return settings.tts_provider.strip().lower()


def _local_tts_provider(voice: str | None = None) -> PiperTTSProvider | MayaTTSProvider:
    provider_name = _selected_tts_provider_name()
    if provider_name == "piper":
        if settings.piper_model_path is None:
            raise HTTPException(
                status_code=503,
                detail="Configure PIPER_MODEL_PATH and install Piper with a local voice model",
            )
        return PiperTTSProvider(
            settings.piper_model_path,
            executable=settings.piper_executable,
        )
    if provider_name == "maya":
        if not settings.maya_python_executable:
            raise HTTPException(
                status_code=503,
                detail="Configure MAYA_PYTHON_EXECUTABLE with a Maya 2 Native virtual environment",
            )
        try:
            provider = MayaTTSProvider(
                settings.maya_python_executable,
                voice=voice or settings.maya_default_voice,
                model_id=settings.maya_model_id,
                language=settings.maya_language,
                worker_script=settings.maya_worker_script,
                max_seats=settings.maya_max_seats,
                timeout_seconds=settings.maya_timeout_seconds,
            )
        except ValueError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if not provider.available():
            raise HTTPException(
                status_code=503,
                detail=(
                    "Maya 2 Native runtime is unavailable; check MAYA_PYTHON_EXECUTABLE "
                    "and the worker script"
                ),
            )
        return provider
    raise HTTPException(
        status_code=503,
        detail=f"Unsupported TTS_PROVIDER: {settings.tts_provider}",
    )


@app.post("/api/v1/voice/preview")
def preview_local_voice(payload: SpeechPreviewRequest):
    """Synthesize one local voice preview with the configured TTS provider."""
    provider_name = _selected_tts_provider_name()
    voice = payload.voice or (
        settings.maya_default_voice if provider_name == "maya" else None
    )
    output_path = (
        settings.output_dir / "previews" / f"voice-preview-{uuid4().hex}.wav"
    )
    try:
        result = _local_tts_provider(payload.voice).synthesize(payload.text, output_path)
    except TTSError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "status": "generated",
        "provider": provider_name,
        "voice": voice,
        "output_path": result.output_path.as_posix(),
        "character_count": result.character_count,
    }


@app.post("/api/v1/voice/render-story")
def render_local_story_narration(payload: StoryNarrationRequest):
    """Synthesize each scene's narration and assemble a timed episode audio track."""
    provider_name = _selected_tts_provider_name()
    voice = payload.voice or (
        settings.maya_default_voice if provider_name == "maya" else None
    )
    try:
        provider = _local_tts_provider(payload.voice)
        story = StoryPackage.model_validate(payload.story_package)
        render_id = uuid4().hex
        render_dir = settings.output_dir / "previews" / "narration" / render_id
        output_path = settings.output_dir / "previews" / f"story-narration-{render_id}.m4a"
        result = render_story_narration(
            story,
            provider,
            render_dir,
            output_path,
        )
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (NarrationError, TTSError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "status": "generated",
        "provider": provider_name,
        "voice": voice,
        "output_path": result.output_path.as_posix(),
        "scene_audio_paths": [path.as_posix() for path in result.scene_audio_paths],
        "duration_seconds": result.total_duration_seconds,
    }


@app.post(
    "/api/v1/projects/{project_id}/voice/render-narration",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
)
def render_project_narration(
    project_id: int,
    payload: StoryNarrationRequest,
    db: DbSession,
):
    """Render scene-aligned narration and store it as a pending-review asset."""
    _require_project(db, project_id)
    provider_name = _selected_tts_provider_name()
    voice = payload.voice or (
        settings.maya_default_voice if provider_name == "maya" else None
    )
    try:
        provider = _local_tts_provider(payload.voice)
        story = StoryPackage.model_validate(payload.story_package)
        ensure_story_approved(db, project_id)
        _validate_story_matches_project(db, project_id, story)
        render_id = uuid4().hex
        render_dir = settings.output_dir / "previews" / "narration" / render_id
        output_path = settings.output_dir / "previews" / f"story-narration-{render_id}.m4a"
        result = render_story_narration(
            story,
            provider,
            render_dir,
            output_path,
        )
        return import_narration_track(
            db,
            project_id=project_id,
            source_path=result.output_path,
            asset_root=settings.output_dir,
            generation_metadata={
                "render_id": render_id,
                "duration_seconds": result.total_duration_seconds,
                "scene_audio_paths": [path.as_posix() for path in result.scene_audio_paths],
                "tts_provider": provider_name,
                "voice": voice,
            },
            source_label=f"local_{provider_name}",
        )
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (NarrationError, TTSError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AssetPipelineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
