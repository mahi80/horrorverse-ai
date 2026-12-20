from pathlib import Path
from unittest.mock import patch

import pytest

from horrorverse.multilingual import SubtitleCue, mux_bilingual_mp4, write_srt


def test_write_srt_preserves_hindi_utf8(tmp_path):
    path = write_srt(
        [SubtitleCue(0, 2.25, "दरवाज़ा अपने आप खुल गया।"),
         SubtitleCue(2.5, 4, "The door opened by itself.")],
        tmp_path / "captions.srt",
    )
    text = path.read_text(encoding="utf-8")
    assert "दरवाज़ा" in text
    assert "00:00:00,000 --> 00:00:02,250" in text
    assert "2\n00:00:02,500" in text


def test_srt_rejects_overlapping_cues(tmp_path):
    with pytest.raises(ValueError, match="overlaps"):
        write_srt(
            [SubtitleCue(0, 3, "पहला"), SubtitleCue(2, 4, "दूसरा")],
            tmp_path / "bad.srt",
        )


def test_srt_rejects_empty_cue(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        write_srt([SubtitleCue(0, 1, " ")], tmp_path / "bad.srt")


def test_mux_maps_two_audio_and_subtitle_tracks(tmp_path, monkeypatch):
    files = []
    for name in ("video.mp4", "hindi.m4a", "english.m4a", "hi.srt", "en.srt"):
        path = tmp_path / name
        path.touch()
        files.append(path)
    monkeypatch.setattr("horrorverse.multilingual.shutil.which", lambda _: "/usr/bin/ffmpeg")

    def fake_run(command, **kwargs):
        Path(command[-1]).write_bytes(b"mp4")
        return type("Result", (), {"stderr": "", "stdout": ""})()

    with patch("horrorverse.multilingual.subprocess.run", side_effect=fake_run) as run:
        result = mux_bilingual_mp4(*files, tmp_path / "bilingual.mp4")
    command = run.call_args.args[0]
    assert result.is_file()
    assert command.count("-map") == 5
    assert "language=hin" in command
    assert "language=eng" in command
    assert command[command.index("-disposition:a:0") + 1] == "default"


def test_mux_requires_all_inputs(tmp_path):
    with pytest.raises(FileNotFoundError):
        mux_bilingual_mp4(
            *(tmp_path / name for name in ("v.mp4", "hi.m4a", "en.m4a", "hi.srt", "en.srt")),
            tmp_path / "out.mp4",
        )
