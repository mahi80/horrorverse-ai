"""Structured fear direction, intensity presets and safe mobile playback policy."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class FearType(StrEnum):
    SUSPENSE = "suspense"
    FALSE_SCARE = "false_scare"
    SUDDEN_REVEAL = "sudden_reveal"
    PSYCHOLOGICAL = "psychological"
    EMOTIONAL_REVEAL = "emotional_reveal"


class VisualCue(StrEnum):
    HARD_CUT = "hard_cut"
    MICRO_PUSH_IN = "micro_push_in"
    SHADOW_REVEAL = "shadow_reveal"
    FOCUS_PULL = "focus_pull"
    HOLD_ON_EMPTY_FRAME = "hold_on_empty_frame"


class FearBeat(BaseModel):
    """A reviewable scare beat placed on a scene-relative timeline."""

    scene_number: int = Field(ge=1)
    offset_seconds: float = Field(ge=0, le=180)
    fear_type: FearType
    intensity: int = Field(ge=1, le=5)
    setup: str = Field(min_length=10, max_length=1000)
    visual_event: str = Field(min_length=5, max_length=1000)
    visual_cue: VisualCue = VisualCue.HARD_CUT
    audio_cue: str = Field(min_length=3, max_length=160)
    silence_before_seconds: float = Field(default=0.8, ge=0, le=5)
    aftermath_seconds: float = Field(default=2.0, ge=0, le=15)
    duration_seconds: float = Field(default=0.8, ge=0.1, le=5)
    requires_human_approval: bool = True


class FearProfile(BaseModel):
    preset: int = Field(default=5, ge=1, le=5)
    name: str = "extreme_cinematic"
    beats: list[FearBeat] = Field(default_factory=list, max_length=80)

    @model_validator(mode="after")
    def validate_extreme_profile(self) -> FearProfile:
        if self.preset == 5 and self.name != "extreme_cinematic":
            raise ValueError("Preset 5 must use the extreme_cinematic profile")
        ordered = sorted(self.beats, key=lambda beat: (beat.scene_number, beat.offset_seconds))
        if ordered != self.beats:
            raise ValueError("Fear beats must be ordered by scene and offset")
        return self


class MobilePlaybackControls(BaseModel):
    """Viewer-controlled settings; safe defaults always override production intensity."""

    sound_enabled: bool = True
    vibration_enabled: bool = False
    reduced_motion: bool = False
    photosensitivity_safe: bool = True
    maximum_audio_peak: float = Field(default=0.85, ge=0.1, le=0.95)
    allow_sudden_reveals: bool = True
    allow_haptics: bool = False


FEAR_PRESETS: dict[int, dict[str, object]] = {
    1: {"name": "atmospheric", "max_beats_per_minute": 1, "max_beat_intensity": 1},
    2: {"name": "psychological", "max_beats_per_minute": 2, "max_beat_intensity": 2},
    3: {"name": "suspenseful", "max_beats_per_minute": 3, "max_beat_intensity": 3},
    4: {"name": "intense", "max_beats_per_minute": 4, "max_beat_intensity": 4},
    5: {"name": "extreme_cinematic", "max_beats_per_minute": 5, "max_beat_intensity": 5},
}


def validate_fear_profile(
    profile: FearProfile,
    scene_durations: dict[int, float],
    *,
    controls: MobilePlaybackControls | None = None,
) -> FearProfile:
    """Validate scene placement and enforce playback safety independent of preset."""
    settings = controls or MobilePlaybackControls()
    preset = FEAR_PRESETS[profile.preset]
    total_minutes = max(sum(scene_durations.values()) / 60, 1 / 60)
    beat_rate = len(profile.beats) / total_minutes
    for beat in profile.beats:
        if beat.intensity > int(preset["max_beat_intensity"]):
            raise ValueError("Fear beat intensity exceeds the selected preset limit")
        if not beat.requires_human_approval:
            raise ValueError("Every fear beat must require human approval")
        duration = scene_durations.get(beat.scene_number)
        if duration is None:
            raise ValueError(f"Fear beat references unknown scene {beat.scene_number}")
        beat_end = beat.offset_seconds + beat.duration_seconds + beat.aftermath_seconds
        if beat_end > duration:
            raise ValueError(f"Fear beat exceeds scene {beat.scene_number} duration")
        if beat.visual_cue == VisualCue.MICRO_PUSH_IN and settings.reduced_motion:
            raise ValueError("Micro push-in is disabled by reduced-motion settings")
        if beat.fear_type == FearType.SUDDEN_REVEAL and not settings.allow_sudden_reveals:
            raise ValueError("Sudden reveals are disabled by viewer settings")
    if beat_rate > float(preset["max_beats_per_minute"]):
        raise ValueError("Fear beat density exceeds the selected preset limit")
    return profile


def mobile_playback_config(controls: MobilePlaybackControls) -> dict[str, object]:
    """Return safe client settings; intensity cannot override viewer preferences."""
    return {
        **controls.model_dump(),
        "maximum_audio_peak": min(controls.maximum_audio_peak, 0.85),
        "flash_effects": False,
        "strobe_effects": False,
        "auto_full_volume": False,
        "haptics_require_opt_in": True,
        "respect_device_reduced_motion": True,
    }
