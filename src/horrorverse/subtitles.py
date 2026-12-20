"""Subtitle rendering helpers for FFmpeg episode exports."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class SubtitleRenderError(RuntimeError):
    """Raised when FFmpeg cannot render subtitles into a video."""


def burn_subtitles(
    video_path: Path,
    subtitle_path: Path,
    output_path: Path,
    *,
    ffmpeg: str = "ffmpeg",
    font_name: str = "Noto Sans Devanagari",
    font_size: int = 24,
) -> Path:
    """Burn an SRT track into a video, with a font family suitable for Hindi."""
    for path in (video_path, subtitle_path):
        if not path.expanduser().is_file():
            raise FileNotFoundError(path)
    if shutil.which(ffmpeg) is None:
        raise SubtitleRenderError("FFmpeg must be installed and available on PATH")
    if not font_name.strip():
        raise ValueError("font_name cannot be empty")
    if not 8 <= font_size <= 96:
        raise ValueError("font_size must be between 8 and 96")
    output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Escape only the path for FFmpeg's subtitles filter grammar. The filter
    # argument itself is passed as one argv item; no shell is involved.
    subtitle_file = str(subtitle_path.expanduser().resolve())
    escaped = subtitle_file.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    style = f"FontName={font_name},FontSize={font_size},Outline=2,Shadow=1,MarginV=36"
    command = [
        ffmpeg, "-hide_banner", "-y",
        "-i", str(video_path.expanduser().resolve()),
        "-vf", f"subtitles='{escaped}':force_style='{style}'",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "copy", "-movflags", "+faststart", str(output_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr or str(exc)
        raise SubtitleRenderError(
            "Subtitle burn-in failed. Check that FFmpeg has libass support "
            f"and the requested font is installed: {detail[-2000:]}"
        ) from exc
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise SubtitleRenderError("FFmpeg did not create a non-empty subtitled video")
    return output_path
