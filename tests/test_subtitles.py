from pathlib import Path
from unittest.mock import patch

import pytest

from horrorverse.subtitles import SubtitleRenderError, burn_subtitles


def test_burn_subtitles_builds_filter_and_creates_output(tmp_path, monkeypatch):
    video = tmp_path / "episode.mp4"
    subtitles = tmp_path / "captions.srt"
    output = tmp_path / "subtitled.mp4"
    video.touch()
    subtitles.write_text("1\\n00:00:00,000 --> 00:00:01,000\\nनमस्ते", encoding="utf-8")
    monkeypatch.setattr("horrorverse.subtitles.shutil.which", lambda _: "/usr/bin/ffmpeg")

    def fake_run(command, **kwargs):
        Path(command[-1]).write_bytes(b"mp4")
        return type("Result", (), {"stderr": "", "stdout": ""})()

    with patch("horrorverse.subtitles.subprocess.run", side_effect=fake_run) as run:
        result = burn_subtitles(video, subtitles, output)
    command = run.call_args.args[0]
    assert result.is_file()
    assert "subtitles=" in command[command.index("-vf") + 1]
    assert "Noto Sans Devanagari" in command[command.index("-vf") + 1]


def test_burn_subtitles_validates_font_size(tmp_path):
    video = tmp_path / "episode.mp4"
    subtitles = tmp_path / "captions.srt"
    video.touch()
    subtitles.touch()
    with pytest.raises(ValueError, match="font_size"):
        burn_subtitles(video, subtitles, tmp_path / "out.mp4", font_size=120)


def test_burn_subtitles_reports_missing_libass_failure(tmp_path, monkeypatch):
    video = tmp_path / "episode.mp4"
    subtitles = tmp_path / "captions.srt"
    video.touch()
    subtitles.touch()
    monkeypatch.setattr("horrorverse.subtitles.shutil.which", lambda _: "/usr/bin/ffmpeg")
    import subprocess

    with patch(
        "horrorverse.subtitles.subprocess.run",
        side_effect=subprocess.CalledProcessError(1, ["ffmpeg"], stderr="No such filter: subtitles"),
    ), pytest.raises(SubtitleRenderError, match="libass"):
        burn_subtitles(video, subtitles, tmp_path / "out.mp4")
