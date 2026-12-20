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

from horrorverse.fear_engine import FearBeat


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
        narration_track: Path | None = None,
        crf: int = 20,
        fit_mode: str = "contain",
        transition_seconds: float = 0.0,
        fear_beats: list[FearBeat] | None = None,
        subtitle_path: Path | None = None,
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
        if narration_track is not None and not narration_track.is_file():
            raise FileNotFoundError(narration_track)
        if subtitle_path is not None:
            if not subtitle_path.is_file():
                raise FileNotFoundError(subtitle_path)
            if subtitle_path.suffix.lower() != ".srt":
                raise ValueError("Only UTF-8 SRT subtitle files are supported")
        if not self.available():
            raise RenderError("FFmpeg and FFprobe must both be installed and on PATH")

        timeline_duration = sum(scene.duration_seconds for scene in scenes)
        if transition_seconds:
            timeline_duration -= transition_seconds * (len(scenes) - 1)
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
        audio_label = f"[{len(scenes)}:a]"
        if soundtrack is not None:
            command += ["-i", str(soundtrack.resolve())]
            scene_offsets: dict[int, float] = {}
            elapsed = 0.0
            for scene_index, scene in enumerate(scenes, start=1):
                scene_offsets[scene_index] = elapsed
                elapsed += scene.duration_seconds
            for beat_index, beat in enumerate(fear_beats or []):
                if beat.scene_number not in scene_offsets:
                    raise ValueError(f"Fear beat references unknown scene {beat.scene_number}")
                if beat.offset_seconds + beat.duration_seconds > scenes[beat.scene_number - 1].duration_seconds:
                    raise ValueError(f"Fear beat exceeds scene {beat.scene_number} duration")
                start = scene_offsets[beat.scene_number] + beat.offset_seconds
                duck_start = max(0.0, start - beat.silence_before_seconds)
                duck_end = start + beat.duration_seconds + beat.aftermath_seconds
                next_label = f"[fearaudio{beat_index}]"
                filters.append(
                    f"{audio_label}volume=0.08:enable='between(t,{duck_start:.3f},{duck_end:.3f})'{next_label}"
                )
                audio_label = next_label
            if fear_beats:
                filters.append(f"{audio_label}anull[aout]")
                audio_label = "[aout]"
            if narration_track is None:
                filters.append(
                    f"{audio_label}atrim=duration={timeline_duration:.6f},"
                    "asetpts=PTS-STARTPTS[atrimmed]"
                )
                audio_label = "[atrimmed]"
        video_label = "[vout]"
        if subtitle_path is not None:
            subtitle_file = str(subtitle_path.resolve())
            for character in ("\\", ":", "'", ",", "[", "]"):
                subtitle_file = subtitle_file.replace(character, "\\" + character)
            filters.append(
                f"[vout]subtitles=filename='{subtitle_file}':"
                "force_style='FontName=Noto Sans Devanagari,FontSize=22,"
                "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                "BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=110'[vsub]"
            )
            video_label = "[vsub]"
        narration_index = None
        if narration_track is not None:
            command += ["-i", str(narration_track.resolve())]
            narration_index = len(scenes) + (1 if soundtrack is not None else 0)
            filters.append(
                f"[{narration_index}:a]volume=1,"
                f"atrim=duration={timeline_duration:.6f},asetpts=PTS-STARTPTS[narration]"
            )
            if soundtrack is not None:
                filters.append(
                    f"[narration]{audio_label}amix=inputs=2:duration=longest:"
                    "normalize=0,alimiter=limit=0.95,"
                    f"atrim=duration={timeline_duration:.6f},asetpts=PTS-STARTPTS[aout]"
                )
            else:
                filters.append("[narration]anull[aout]")
        command += ["-filter_complex", ";".join(filters), "-map", video_label]
        if narration_index is not None:
            command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        elif soundtrack is not None:
            command += ["-map", audio_label,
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
        narration_track: Path | None = None,
        fps: int = 30,
        crf: int = 21,
        subtitle_path: Path | None = None,
    ) -> RenderResult:
        """Render a selected sequence as a 9:16 social teaser (1080x1920)."""
        return self.render(
            scenes,
            output_path,
            width=1080,
            height=1920,
            fps=fps,
            soundtrack=soundtrack,
            narration_track=narration_track,
            crf=crf,
            fit_mode="cover",
            subtitle_path=subtitle_path,
        )
