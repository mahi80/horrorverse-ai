import pytest

from horrorverse.fear_engine import (
    FEAR_PRESETS,
    FearBeat,
    FearProfile,
    FearType,
    MobilePlaybackControls,
    VisualCue,
    mobile_playback_config,
    validate_fear_profile,
)


def _beat(**changes):
    values = {
        "scene_number": 1,
        "offset_seconds": 2.0,
        "fear_type": FearType.SUDDEN_REVEAL,
        "intensity": 5,
        "setup": "A character hears breathing behind the locked door.",
        "visual_event": "A silhouette appears in the doorway.",
        "visual_cue": VisualCue.SHADOW_REVEAL,
        "audio_cue": "cinematic_low_impact",
    }
    values.update(changes)
    return FearBeat(**values)


def test_extreme_cinematic_profile_is_structured_and_ordered():
    profile = FearProfile(preset=5, name="extreme_cinematic", beats=[_beat()])
    assert FEAR_PRESETS[5]["name"] == "extreme_cinematic"
    assert profile.beats[0].requires_human_approval


def test_profile_rejects_unordered_beats():
    with pytest.raises(ValueError, match="ordered"):
        FearProfile(
            preset=5,
            name="extreme_cinematic",
            beats=[_beat(offset_seconds=4), _beat(offset_seconds=1)],
        )


def test_profile_rejects_scene_overrun_and_unknown_scene():
    profile = FearProfile(beats=[_beat(offset_seconds=9)])
    with pytest.raises(ValueError, match="exceeds scene"):
        validate_fear_profile(profile, {1: 10})
    with pytest.raises(ValueError, match="unknown scene"):
        validate_fear_profile(profile, {2: 10})


def test_mobile_controls_can_disable_sudden_reveals_and_motion():
    profile = FearProfile(beats=[_beat()])
    controls = MobilePlaybackControls(
        allow_sudden_reveals=False,
        reduced_motion=True,
    )
    with pytest.raises(ValueError, match="disabled"):
        validate_fear_profile(profile, {1: 10}, controls=controls)


def test_mobile_policy_caps_audio_and_disables_flash_and_strobe():
    policy = mobile_playback_config(
        MobilePlaybackControls(maximum_audio_peak=0.95, allow_haptics=True)
    )
    assert policy["maximum_audio_peak"] == 0.85
    assert policy["flash_effects"] is False
    assert policy["strobe_effects"] is False
    assert policy["haptics_require_opt_in"] is True



def test_preset_caps_intensity_and_requires_human_approval():
    intense = _beat(intensity=5)
    profile = FearProfile(preset=3, name="suspenseful", beats=[intense])
    with pytest.raises(ValueError, match="intensity exceeds"):
        validate_fear_profile(profile, {1: 60})
    unreviewed = _beat(requires_human_approval=False)
    profile = FearProfile(beats=[unreviewed])
    with pytest.raises(ValueError, match="human approval"):
        validate_fear_profile(profile, {1: 60})


def test_preset_caps_fear_beat_density():
    beats = [
        _beat(offset_seconds=1),
        _beat(offset_seconds=3),
        _beat(offset_seconds=5),
        _beat(offset_seconds=7),
        _beat(offset_seconds=9),
        _beat(offset_seconds=11),
    ]
    profile = FearProfile(preset=5, name="extreme_cinematic", beats=beats)
    with pytest.raises(ValueError, match="density"):
        validate_fear_profile(profile, {1: 60})
