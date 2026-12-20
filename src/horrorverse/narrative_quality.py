"""Narrative realism and suspense contracts for grounded horror storytelling."""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class RealismProfile(BaseModel):
    """Story bible that keeps supernatural horror grounded in believable life."""

    setting_detail: str = Field(
        default="A specific, ordinary place with practical geography and routines.",
        min_length=10,
        max_length=1000,
    )
    everyday_behaviours: list[str] = Field(default_factory=list, max_length=12)
    human_motives: list[str] = Field(default_factory=list, max_length=12)
    supernatural_rules: list[str] = Field(default_factory=list, max_length=12)
    evidence_and_ambiguity: list[str] = Field(default_factory=list, max_length=12)
    cultural_grounding: str = Field(
        default="Use locally plausible language, routines and details without stereotypes.",
        min_length=10,
        max_length=1000,
    )
    realism_checks: list[str] = Field(default_factory=list, max_length=20)


class SuspenseBeat(BaseModel):
    """A question planted for the viewer and paid off later."""

    scene_number: int = Field(ge=1)
    viewer_question: str = Field(min_length=8, max_length=500)
    planted_clue: str = Field(min_length=5, max_length=500)
    escalation: str = Field(min_length=5, max_length=500)
    payoff_scene: int = Field(ge=1)
    payoff: str = Field(min_length=5, max_length=700)
    reveal_strength: int = Field(default=2, ge=1, le=5)

    @model_validator(mode="after")
    def payoff_follows_setup(self) -> SuspenseBeat:
        if self.payoff_scene <= self.scene_number:
            raise ValueError("Suspense payoff must occur after its setup scene")
        return self


class NarrativeQuality(BaseModel):
    realism: RealismProfile = Field(default_factory=RealismProfile)
    suspense_beats: list[SuspenseBeat] = Field(default_factory=list, max_length=40)
    fiction_disclosure: str = "This is a fictional horror story."

    @model_validator(mode="after")
    def validate_suspense_map(self) -> NarrativeQuality:
        for beat in self.suspense_beats:
            if beat.payoff_scene <= beat.scene_number:
                raise ValueError("Every planted question needs a later payoff")
        return self
