from enum import StrEnum
from pydantic import BaseModel, Field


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
    duration_seconds: int = Field(default=6, ge=1, le=60)
    sound_design: str = ""
    image_path: str | None = None
    video_path: str | None = None


class CreateProjectRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    premise: str = Field(min_length=10, max_length=5000)
    target_platforms: list[str] = Field(default_factory=lambda: ["youtube"])
    visual_style: str = "cinematic dark horror"


class Project(BaseModel):
    id: str
    title: str
    premise: str
    status: ProjectStatus = ProjectStatus.DRAFT
    target_platforms: list[str]
    scenes: list[Scene] = Field(default_factory=list)
