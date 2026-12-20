"""Per-scene and background audio mixing with FFmpeg."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioSegment:
    """Audio aligned to a scene-relative position on the episode timeline."""

    media_path: Path
    start_seconds: float
    duration_seconds: float
    volume: float = 1.0


class AudioMixError(RuntimeError):
    """Raised when FFmpeg cannot create the requested audio mix."""


def mix_scene_audio(
    segments: list[AudioSegment],
    output_path: Path,
    *,
    total_duration_seconds: float,
    soundtrack: Path | None = None,
    soundtrack_volume: float = 0.18,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """Mix timed scene audio and optional background music into one AAC track."""
    if total_duration_seconds <= 0:
        raise ValueError("total_duration_seconds must be positive")
    if not segments and soundtrack is None:
        raise ValueError("At least one audio segment or a soundtrack is required")
    if not 0 <= soundtrack_volume <= 2:
        raise ValueError("soundtrack_volume must be between 0 and 2")
    for segment in segments:
        if segment.start_seconds < 0 or segment.duration_seconds <= 0:
            raise ValueError("Audio segment timing must be non-negative with positive duration")
        if segment.start_seconds + segment.duration_seconds > total_duration_seconds + 0.001:
            raise ValueError("Audio segment extends beyond the requested timeline")
        if not 0 <= segment.volume <= 4:
            raise ValueError("Audio segment volume must be between 0 and 4")
        if not segment.media_path.expanduser().is_file():
            raise FileNotFoundError(segment.media_path)
    if soundtrack is not None and not soundtrack.expanduser().is_file():
        raise FileNotFoundError(soundtrack)
    if shutil.which(ffmpeg) is None:
        raise AudioMixError("FFmpeg must be installed and available on PATH")

    output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-hide_banner", "-y"]
    filters: list[str] = []
    labels: list[str] = []
    for index, segment in enumerate(segments):
        command += ["-i", str(segment.media_path.expanduser().resolve())]
        delay = round(segment.start_seconds * 1000)
        filters.append(
            f"[{index}:a]atrim=duration={segment.duration_seconds},"
            f"asetpts=PTS-STARTPTS,volume={segment.volume},"
            f"adelay={delay}|{delay},apad,atrim=duration={total_duration_seconds}"
            f"[scene{index}]"
        )
        labels.append(f"[scene{index}]")
    if soundtrack is not None:
        soundtrack_index = len(segments)
        command += ["-stream_loop", "-1", "-i", str(soundtrack.expanduser().resolve())]
        filters.append(
            f"[{soundtrack_index}:a]atrim=duration={total_duration_seconds},"
            f"asetpts=PTS-STARTPTS,volume={soundtrack_volume}[music]"
        )
        labels.append("[music]")
    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:duration=longest:dropout_transition=2:normalize=0,"
        + f"atrim=duration={total_duration_seconds},alimiter=limit=0.95[aout]"
    )
    command += [
        "-filter_complex", ";".join(filters), "-map", "[aout]",
        "-c:a", "aac", "-b:a", "192k", "-t", str(total_duration_seconds),
        "-movflags", "+faststart", str(output_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr or str(exc)
        raise AudioMixError(f"FFmpeg audio mix failed: {detail[-2000:]}") from exc
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise AudioMixError("FFmpeg did not create a non-empty audio mix")
    return output_path
