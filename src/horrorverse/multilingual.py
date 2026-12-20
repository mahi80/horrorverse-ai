"""Bilingual subtitle and selectable Hindi/English audio packaging helpers."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SubtitleCue:
    start_seconds: float
    end_seconds: float
    text: str


def _timestamp(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_srt(cues: list[SubtitleCue], output_path: Path) -> Path:
    """Write validated subtitle cues to UTF-8 SRT, preserving Devanagari text."""
    if not cues:
        raise ValueError("At least one subtitle cue is required")
    previous_end = -1.0
    blocks: list[str] = []
    for index, cue in enumerate(cues, start=1):
        if cue.start_seconds < 0 or cue.end_seconds <= cue.start_seconds:
            raise ValueError(f"Invalid timing in subtitle cue {index}")
        if cue.start_seconds < previous_end:
            raise ValueError(f"Subtitle cue {index} overlaps the previous cue")
        if not cue.text.strip():
            raise ValueError(f"Subtitle cue {index} has empty text")
        previous_end = cue.end_seconds
        blocks.append(
            f"{index}\n{_timestamp(cue.start_seconds)} --> "
            f"{_timestamp(cue.end_seconds)}\n{cue.text.strip()}"
        )
    output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return output_path


def mux_bilingual_mp4(
    video_path: Path,
    hindi_audio: Path,
    english_audio: Path,
    hindi_subtitles: Path,
    english_subtitles: Path,
    output_path: Path,
    *,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """Mux selectable Hindi-default/English audio and Hindi/English subtitle tracks."""
    inputs = [video_path, hindi_audio, english_audio, hindi_subtitles, english_subtitles]
    for path in inputs:
        if not path.expanduser().is_file():
            raise FileNotFoundError(path)
    if shutil.which(ffmpeg) is None:
        raise RuntimeError("FFmpeg must be installed and available on PATH")
    output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-hide_banner", "-y",
        "-i", str(video_path.resolve()),
        "-i", str(hindi_audio.resolve()),
        "-i", str(english_audio.resolve()),
        "-i", str(hindi_subtitles.resolve()),
        "-i", str(english_subtitles.resolve()),
        "-map", "0:v:0", "-map", "1:a:0", "-map", "2:a:0",
        "-map", "3:0", "-map", "4:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-c:s", "mov_text",
        "-metadata:s:a:0", "language=hin", "-metadata:s:a:0", "title=Hindi",
        "-metadata:s:a:1", "language=eng", "-metadata:s:a:1", "title=English",
        "-metadata:s:s:0", "language=hin", "-metadata:s:s:0", "title=Hindi",
        "-metadata:s:s:1", "language=eng", "-metadata:s:s:1", "title=English",
        "-disposition:a:0", "default", "-disposition:a:1", "0",
        "-disposition:s:0", "0", "-disposition:s:1", "0",
        "-movflags", "+faststart", str(output_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr or str(exc)
        raise RuntimeError(f"Could not mux bilingual MP4: {detail[-2000:]}") from exc
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError("FFmpeg did not create a non-empty bilingual MP4")
    return output_path
