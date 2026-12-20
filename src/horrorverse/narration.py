"""Turn a structured episode script into a timed local narration mix."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from horrorverse.audio import AudioMixError, AudioSegment, mix_scene_audio
from horrorverse.story import StoryPackage
from horrorverse.tts import SpeechResult


class SpeechProvider(Protocol):
    """Any local TTS adapter that can synthesize a scene to a WAV file."""

    def synthesize(self, text: str, output_path: Path) -> SpeechResult: ...


class NarrationError(RuntimeError):
    """Raised when scene narration cannot be aligned to the episode timeline."""


@dataclass(frozen=True)
class NarrationResult:
    output_path: Path
    scene_audio_paths: tuple[Path, ...]
    total_duration_seconds: float


def _audio_duration(path: Path, ffprobe: str) -> float:
    if shutil.which(ffprobe) is None:
        raise NarrationError("FFprobe must be installed and available on PATH")
    try:
        result = subprocess.run(
            [
                ffprobe, "-v", "error", "-show_entries", "format=duration",
                "-of", "json", str(path.resolve()),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        duration = float(json.loads(result.stdout)["format"]["duration"])
    except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, ValueError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        raise NarrationError(f"Could not inspect generated narration audio: {detail[-1000:]}") from exc
    if duration <= 0:
        raise NarrationError("Generated narration audio has no positive duration")
    return duration


def render_story_narration(
    story: StoryPackage,
    provider: SpeechProvider,
    output_dir: Path,
    output_path: Path,
    *,
    ffprobe: str = "ffprobe",
    soundtrack: Path | None = None,
    soundtrack_volume: float = 0.12,
) -> NarrationResult:
    """Synthesize each scene separately and mix clips at their scene offsets."""
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    segments: list[AudioSegment] = []
    audio_paths: list[Path] = []
    elapsed = 0.0

    for scene in story.scenes:
        narration = scene.narration.strip()
        if not narration:
            raise NarrationError(f"Scene {scene.scene_number} has no narration text")
        scene_path = output_dir / f"scene-{scene.scene_number:03d}-narration.wav"
        speech = provider.synthesize(narration, scene_path)
        duration = _audio_duration(speech.output_path, ffprobe)
        if duration > scene.duration_seconds + 0.05:
            raise NarrationError(
                f"Scene {scene.scene_number} narration is {duration:.2f}s but the "
                f"scene is {scene.duration_seconds}s; increase scene duration or shorten text"
            )
        segments.append(AudioSegment(
            media_path=speech.output_path,
            start_seconds=elapsed,
            duration_seconds=duration,
            volume=1.0,
        ))
        audio_paths.append(speech.output_path)
        elapsed += scene.duration_seconds

    try:
        mixed_path = mix_scene_audio(
            segments,
            output_path,
            total_duration_seconds=elapsed,
            soundtrack=soundtrack,
            soundtrack_volume=soundtrack_volume,
        )
    except AudioMixError as exc:
        raise NarrationError(str(exc)) from exc
    return NarrationResult(
        output_path=mixed_path,
        scene_audio_paths=tuple(audio_paths),
        total_duration_seconds=elapsed,
    )
