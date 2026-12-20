from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    SCRIPTED = "scripted"
    STORYBOARDED = "storyboarded"
    RENDERING = "rendering"
    READY = "ready"
    FAILED = "failed"


class Scene(BaseModel):
    scene_number: int = Field(ge=1)
    narration: str
    visual_prompt: str
    duration_seconds: int = Field(default=6, ge=1, le=180)
    sound_design: str = ""
    image_path: str | None = None
    video_path: str | None = None


class CreateProjectRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    premise: str = Field(min_length=10, max_length=5000)
    target_platforms: list[str] = Field(default_factory=lambda: ["youtube"])
    visual_style: str = "cinematic dark horror"
    language: str = Field(default="en", min_length=2, max_length=32)
    target_duration_minutes: int = Field(default=10, ge=1, le=180)


class Project(BaseModel):
    id: str
    title: str
    premise: str
    status: ProjectStatus = ProjectStatus.DRAFT
    target_platforms: list[str]
    scenes: list[Scene] = Field(default_factory=list)


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    premise: str
    status: str
    target_platforms: list[str]
    visual_style: str
    language: str
    target_duration_minutes: int
    created_at: datetime
    updated_at: datetime


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    premise: str | None = Field(default=None, min_length=10, max_length=5000)
    status: str | None = Field(default=None, max_length=32)
    target_platforms: list[str] | None = None
    visual_style: str | None = Field(default=None, max_length=240)
    language: str | None = Field(default=None, min_length=2, max_length=32)
    target_duration_minutes: int | None = Field(default=None, ge=1, le=180)


class CharacterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    visual_reference: dict[str, Any] = Field(default_factory=dict)


class CharacterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    description: str
    visual_reference: dict[str, Any]


class SceneCreate(BaseModel):
    sequence_number: int = Field(ge=1)
    narration: str = ""
    visual_prompt: str = ""
    duration_seconds: int = Field(default=6, ge=1, le=180)
    sound_notes: str = ""


class SceneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    sequence_number: int
    narration: str
    visual_prompt: str
    duration_seconds: int
    sound_notes: str
    status: str


class RenderJobCreate(BaseModel):
    job_type: str = Field(min_length=1, max_length=64)


class RenderJobUpdate(BaseModel):
    state: str = Field(pattern="^(running|completed|failed|cancelled)$")
    progress_percent: int = Field(ge=0, le=100)
    error_summary: str | None = Field(default=None, max_length=1000)


class RenderJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    job_type: str
    state: str
    progress_percent: int
    error_summary: str | None
    started_at: datetime | None
    finished_at: datetime | None


class CharacterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    visual_reference: dict[str, Any] | None = None


class SceneUpdate(BaseModel):
    sequence_number: int | None = Field(default=None, ge=1)
    narration: str | None = None
    visual_prompt: str | None = None
    duration_seconds: int | None = Field(default=None, ge=1, le=180)
    sound_notes: str | None = None
    status: str | None = Field(default=None, max_length=32)



class ComfyUIAssetImport(BaseModel):
    scene_id: int = Field(ge=1)
    filename: str = Field(min_length=1, max_length=255)
    subfolder: str = Field(default="", max_length=500)
    source_type: str = Field(default="output", pattern="^output$")
    prompt_id: str = Field(min_length=1, max_length=128)
    generation_metadata: dict[str, Any] = Field(default_factory=dict)


class AssetReviewRequest(BaseModel):
    approved: bool
    reviewer: str = Field(min_length=1, max_length=120)
    notes: str = Field(default="", max_length=1000)


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    scene_id: int | None
    asset_type: str
    relative_path: str
    checksum: str | None
    metadata_json: dict[str, Any]



class ApprovedRenderRequest(BaseModel):
    width: int = Field(default=1920, ge=16, le=3840)
    height: int = Field(default=1080, ge=16, le=2160)
    fps: int = Field(default=24, ge=1, le=60)
    fit_mode: str = Field(default="cover", pattern="^(contain|cover)$")
    transition_seconds: float = Field(default=0, ge=0, le=5)



class SocialTeaserRenderRequest(BaseModel):
    story_package: dict[str, Any]
    max_duration_seconds: int = Field(default=30, ge=15, le=60)
    fps: int = Field(default=30, ge=1, le=60)


class StoryGenerateRequest(BaseModel):
    target_duration_minutes: int = Field(default=10, ge=1, le=180)
    language: str = Field(default="hi", min_length=2, max_length=32)


class StoryNarrationRequest(BaseModel):
    story_package: dict[str, Any]
    voice: str | None = Field(default=None, min_length=1, max_length=64)


class SpeechPreviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice: str | None = Field(default=None, min_length=1, max_length=64)


class SocialCampaignPreviewRequest(BaseModel):
    story_package: dict[str, Any]
    canonical_episode_url: str = Field(min_length=12, max_length=500)
    hashtags: list[str] = Field(default_factory=list, max_length=12)
