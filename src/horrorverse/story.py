"""Structured episode planning contracts and local Ollama story engine."""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from horrorverse.fear_engine import FearProfile
from horrorverse.narrative_quality import NarrativeQuality


class StoryCharacter(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=10, max_length=2000)
    visual_traits: list[str] = Field(min_length=2, max_length=12)


class StoryScene(BaseModel):
    scene_number: int = Field(ge=1)
    heading: str = Field(min_length=3, max_length=160)
    purpose: str = Field(min_length=5, max_length=500)
    narration: str = Field(min_length=1, max_length=5000)
    dialogue: list[str] = Field(default_factory=list, max_length=30)
    visual_prompt: str = Field(min_length=10, max_length=2000)
    duration_seconds: int = Field(ge=1, le=180)
    sound_notes: str = Field(default="", max_length=1000)
    characters: list[str] = Field(default_factory=list, max_length=20)


class StoryPackage(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    language: str = Field(min_length=2, max_length=32)
    logline: str = Field(min_length=10, max_length=500)
    synopsis: str = Field(min_length=50, max_length=5000)
    opening_hook: str = Field(min_length=10, max_length=1000)
    climax: str = Field(min_length=10, max_length=1500)
    ending: str = Field(min_length=10, max_length=1500)
    characters: list[StoryCharacter] = Field(min_length=1, max_length=20)
    scenes: list[StoryScene] = Field(min_length=1, max_length=120)
    fear_profile: FearProfile = Field(default_factory=FearProfile)
    narrative_quality: NarrativeQuality = Field(default_factory=NarrativeQuality)

    @model_validator(mode="after")
    def validate_continuity_references(self) -> StoryPackage:
        numbers = [scene.scene_number for scene in self.scenes]
        if numbers != list(range(1, len(self.scenes) + 1)):
            raise ValueError("Scene numbers must be unique and sequential from 1")
        names = {character.name.casefold() for character in self.characters}
        scene_durations = {scene.scene_number: scene.duration_seconds for scene in self.scenes}
        for scene in self.scenes:
            unknown = [name for name in scene.characters if name.casefold() not in names]
            if unknown:
                raise ValueError(f"Scene {scene.scene_number} references unknown characters: {unknown}")
        from horrorverse.fear_engine import validate_fear_profile
        validate_fear_profile(self.fear_profile, scene_durations)
        for beat in self.narrative_quality.suspense_beats:
            if beat.scene_number not in scene_durations:
                raise ValueError(f"Suspense setup references unknown scene {beat.scene_number}")
            if beat.payoff_scene not in scene_durations:
                raise ValueError(f"Suspense payoff references unknown scene {beat.payoff_scene}")
        return self
