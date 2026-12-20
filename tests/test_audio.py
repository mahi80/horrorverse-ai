import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from horrorverse.audio import AudioMixError, AudioSegment, mix_scene_audio


def test_mix_scene_audio_builds_delayed_scene_and_music_mix(tmp_path, monkeypatch):
    voice = tmp_path / "voice.wav"
    music = tmp_path / "music.wav"
    output = tmp_path / "mix.m4a"
    voice.touch()
    music.touch()
    monkeypatch.setattr("horrorverse.audio.shutil.which", lambda _: "/usr/bin/ffmpeg")

    def fake_run(command, **kwargs):
        Path(command[-1]).write_bytes(b"audio")
        return type("Result", (), {"stdout": "", "stderr": ""})()

    with patch("horrorverse.audio.subprocess.run", side_effect=fake_run) as run:
        result = mix_scene_audio(
            [AudioSegment(voice, 2.5, 3.0, 0.8)],
            output,
            total_duration_seconds=10,
            soundtrack=music,
        )
    command = run.call_args.args[0]
    graph = command[command.index("-filter_complex") + 1]
    assert "adelay=2500|2500" in graph
    assert "amix=inputs=2" in graph
    assert result.read_bytes() == b"audio"


def test_mix_scene_audio_requires_timeline_source(tmp_path):
    with pytest.raises(ValueError, match="At least one"):
        mix_scene_audio([], tmp_path / "mix.m4a", total_duration_seconds=10)


def test_mix_scene_audio_rejects_segments_outside_timeline(tmp_path):
    voice = tmp_path / "voice.wav"
    voice.touch()
    with pytest.raises(ValueError, match="extends beyond"):
        mix_scene_audio(
            [AudioSegment(voice, 8, 3)],
            tmp_path / "mix.m4a",
            total_duration_seconds=10,
        )


def test_mix_scene_audio_wraps_ffmpeg_errors(tmp_path, monkeypatch):
    voice = tmp_path / "voice.wav"
    voice.touch()
    monkeypatch.setattr("horrorverse.audio.shutil.which", lambda _: "/usr/bin/ffmpeg")
    with (
        patch(
            "horrorverse.audio.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, ["ffmpeg"], stderr="bad audio"),
        ),
        pytest.raises(AudioMixError, match="bad audio"),
    ):
        mix_scene_audio(
            [AudioSegment(voice, 0, 2)],
            tmp_path / "mix.m4a",
            total_duration_seconds=2,
        )
