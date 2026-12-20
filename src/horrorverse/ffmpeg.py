"""Safe, provider-independent FFmpeg episode renderer.

This module assembles approved local scene images/videos into an MP4. It never
accepts shell fragments and never downloads assets or model weights.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RenderScene:
    """One ordered scene in the episode timeline."""

    media_path: Path
    duration_seconds: float


@dataclass(frozen=True)
class RenderResult:
    output_path: Path
    duration_seconds: float
    width: int
    height: int


class RenderError(RuntimeError):
    """Raised when FFmpeg cannot produce a valid episode."""


class FFmpegRenderer:
    """Render a sequence of local scene assets into an H.264 MP4."""

    def __init__(self, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe") -> None:
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe

    def available(self) -> bool:
        return shutil.which(self.ffmpeg) is not None and shutil.which(self.ffprobe) is not None

    def render(
        self,
        scenes: list[RenderScene],
        output_path: Path,
        *,
        width: int = 1920,
        height: int = 1080,
        fps: int = 24,
        soundtrack: Path | None = None,
        crf: int = 20,
        fit_mode: str = "contain",
        transition_seconds: float = 0.0,
    ) -> RenderResult:
        if not scenes:
            raise ValueError("At least one scene is required")
        if width < 16 or height < 16 or width % 2 or height % 2:
            raise ValueError("Output width and height must be even numbers of at least 16")
        if not 1 <= fps <= 60:
            raise ValueError("fps must be between 1 and 60")
        if not 0 <= crf <= 51:
            raise ValueError("crf must be between 0 and 51")
        if fit_mode not in {"contain", "cover"}:
            raise ValueError("fit_mode must be 'contain' or 'cover'")
        if transition_seconds < 0:
            raise ValueError("transition_seconds cannot be negative")
        if transition_seconds and len(scenes) < 2:
            raise ValueError("Transitions require at least two scenes")
        if transition_seconds and any(transition_seconds >= scene.duration_seconds for scene in scenes):
            raise ValueError("transition_seconds must be shorter than every scene")
        for scene in scenes:
            if scene.duration_seconds <= 0:
                raise ValueError("Scene duration must be positive")
            if not scene.media_path.is_file():
                raise FileNotFoundError(scene.media_path)
            if scene.media_path.suffix.lower() not in {
                ".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".mkv"
            }:
                raise ValueError(f"Unsupported scene media type: {scene.media_path.suffix}")
        if soundtrack is not None and not soundtrack.is_file():
            raise FileNotFoundError(soundtrack)
        if not self.available():
            raise RenderError("FFmpeg and FFprobe must both be installed and on PATH")

        output_path = output_path.expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = [self.ffmpeg, "-hide_banner", "-y"]
        filters: list[str] = []
        labels: list[str] = []
        for index, scene in enumerate(scenes):
            is_image = scene.media_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
            if is_image:
                command += ["-loop", "1", "-framerate", str(fps),
                            "-t", str(scene.duration_seconds), "-i", str(scene.media_path.resolve())]
            else:
                command += ["-i", str(scene.media_path.resolve())]
            if fit_mode == "contain":
                framing = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
                )
            else:
                framing = (
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                    f"crop={width}:{height}"
                )
            filters.append(
                f"[{index}:v]trim=duration={scene.duration_seconds},"
                f"setpts=PTS-STARTPTS,{framing},"
                f"setsar=1,fps={fps},format=yuv420p[v{index}]"
            )
            labels.append(f"[v{index}]")
        if transition_seconds:
            previous = labels[0]
            elapsed = scenes[0].duration_seconds
            for index in range(1, len(scenes)):
                output_label = f"[xfade{index}]"
                offset = elapsed - transition_seconds * index
                filters.append(
                    f"{previous}{labels[index]}xfade=transition=fade:"
                    f"duration={transition_seconds}:offset={offset}{output_label}"
                )
                previous = output_label
                elapsed += scenes[index].duration_seconds
            filters.append(f"{previous}null[vout]")
        else:
            filters.append("".join(labels) + f"concat=n={len(scenes)}:v=1:a=0[vout]")
        if soundtrack is not None:
            command += ["-i", str(soundtrack.resolve())]
        command += ["-filter_complex", ";".join(filters), "-map", "[vout]"]
        if soundtrack is not None:
            command += ["-map", f"{len(scenes)}:a:0",
                        "-c:a", "aac", "-b:a", "192k", "-shortest"]
        else:
            command += ["-an"]
        command += [
            "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-movflags", "+faststart", str(output_path),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
            probe = subprocess.run(
                [self.ffprobe, "-v", "error", "-show_entries",
                 "format=duration:stream=width,height", "-of", "json", str(output_path)],
                check=True, capture_output=True, text=True,
            )
            metadata = json.loads(probe.stdout)
            video = next(stream for stream in metadata["streams"] if "width" in stream)
            duration = float(metadata["format"]["duration"])
        except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, StopIteration) as exc:
            detail = getattr(exc, "stderr", "") or str(exc)
            raise RenderError(f"FFmpeg render/validation failed: {detail[-2000:]}") from exc
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise RenderError("FFmpeg completed but did not create a non-empty output file")
        return RenderResult(
            output_path=output_path,
            duration_seconds=duration,
            width=int(video["width"]),
            height=int(video["height"]),
        )


    def render_vertical_teaser(
        self,
        scenes: list[RenderScene],
        output_path: Path,
        *,
        soundtrack: Path | None = None,
        fps: int = 30,
        crf: int = 21,
    ) -> RenderResult:
        """Render a selected sequence as a 9:16 social teaser (1080x1920)."""
        return self.render(
            scenes,
            output_path,
            width=1080,
            height=1920,
            fps=fps,
            soundtrack=soundtrack,
            crf=crf,
            fit_mode="cover",
        )
