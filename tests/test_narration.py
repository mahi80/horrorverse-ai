from types import SimpleNamespace
from unittest.mock import patch

import pytest
from test_story import _valid_package

from horrorverse.narration import NarrationError, render_story_narration
from horrorverse.story import StoryPackage


def _story():
    payload = _valid_package()
    payload["scenes"][0]["duration_seconds"] = 60
    return StoryPackage.model_validate(payload)


class FakePiper:
    def synthesize(self, text, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"RIFF" + b"\x00" * 40)
        return SimpleNamespace(output_path=output_path)


def test_story_narration_synthesizes_scene_files_and_mixes_timeline(tmp_path):
    story = _story()
    output = tmp_path / "episode-narration.m4a"
    with (
        patch("horrorverse.narration._audio_duration", return_value=12.0),
        patch("horrorverse.narration.mix_scene_audio", return_value=output) as mixer,
    ):
        result = render_story_narration(
            story, FakePiper(), tmp_path / "scene-audio", output
        )
    assert len(result.scene_audio_paths) == 1
    assert result.total_duration_seconds == 60
    segments = mixer.call_args.args[0]
    assert segments[0].start_seconds == 0
    assert segments[0].duration_seconds == 12
    assert mixer.call_args.kwargs["total_duration_seconds"] == 60


def test_story_narration_rejects_voice_clip_longer_than_scene(tmp_path):
    story = _story()
    with (
        patch("horrorverse.narration._audio_duration", return_value=65.0),
        pytest.raises(NarrationError, match="increase scene duration"),
    ):
        render_story_narration(
            story, FakePiper(), tmp_path / "scene-audio", tmp_path / "mix.m4a"
        )


def test_story_narration_rejects_empty_scene_narration(tmp_path):
    payload = _valid_package()
    payload["scenes"][0]["narration"] = "   "
    story = StoryPackage.model_validate(payload)
    with pytest.raises(NarrationError, match="no narration text"):
        render_story_narration(
            story, FakePiper(), tmp_path / "scene-audio", tmp_path / "mix.m4a"
        )


class FakeMaya:
    def __init__(self, voice):
        self.voice = voice

    def synthesize(self, text, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"RIFF" + b"\x00" * 40)
        return SimpleNamespace(output_path=output_path, voice=self.voice)


def test_story_narration_uses_maya_provider_without_changing_timeline(tmp_path):
    story = _story()
    output = tmp_path / "episode-narration.m4a"
    with (
        patch("horrorverse.narration._audio_duration", return_value=12.0),
        patch("horrorverse.narration.mix_scene_audio", return_value=output) as mixer,
    ):
        result = render_story_narration(
            story, FakeMaya("Malini"), tmp_path / "scene-audio", output
        )
    assert len(result.scene_audio_paths) == 1
    assert result.scene_audio_paths[0].read_bytes().startswith(b"RIFF")
    assert result.total_duration_seconds == 60
    assert mixer.call_args.kwargs["total_duration_seconds"] == 60
