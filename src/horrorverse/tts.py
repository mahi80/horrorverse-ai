"""Local text-to-speech adapters; model weights are user-managed."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAYA_VOICE = "Vasant"
DEFAULT_MAYA_MODEL_ID = "maya-research/maya2-native"
_MAX_SPEECH_CHARS = 5000
_VOICE_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9 _-]{0,63}$")
_LANGUAGE_PATTERN = re.compile(r"^[a-z]{2,8}$")


class TTSError(RuntimeError):
    """Raised when local speech synthesis cannot produce a valid WAV file."""


@dataclass(frozen=True)
class SpeechResult:
    output_path: Path
    model_path: Path
    character_count: int


def _normalized_speech_text(text: str) -> str:
    normalized = text.strip()
    if not normalized:
        raise ValueError("Speech text cannot be empty")
    if len(normalized) > _MAX_SPEECH_CHARS:
        raise ValueError("Speech text cannot exceed 5000 characters")
    return normalized


def _validated_voice(voice: str) -> str:
    normalized = voice.strip()
    if not _VOICE_PATTERN.fullmatch(normalized):
        raise ValueError("Maya voice must be a built-in voice name such as Vasant or Malini")
    return normalized


class PiperTTSProvider:
    """Synthesize one narration segment with an explicitly installed Piper voice."""

    def __init__(
        self,
        model_path: Path,
        *,
        executable: str = "piper",
        length_scale: float = 1.0,
        noise_scale: float = 0.667,
        noise_w_scale: float = 0.8,
    ) -> None:
        if length_scale <= 0 or noise_scale < 0 or noise_w_scale < 0:
            raise ValueError("Piper synthesis settings must be non-negative and length_scale positive")
        self.model_path = model_path.expanduser().resolve()
        self.executable = executable
        self.length_scale = length_scale
        self.noise_scale = noise_scale
        self.noise_w_scale = noise_w_scale

    def available(self) -> bool:
        model_config = Path(f"{self.model_path}.json")
        return (
            shutil.which(self.executable) is not None
            and self.model_path.is_file()
            and model_config.is_file()
        )

    def synthesize(self, text: str, output_path: Path) -> SpeechResult:
        """Write speech to WAV; never download voices or invoke a shell."""
        normalized = _normalized_speech_text(text)
        if not self.model_path.is_file():
            raise TTSError(f"Piper voice model does not exist: {self.model_path}")
        model_config = Path(f"{self.model_path}.json")
        if not model_config.is_file():
            raise TTSError(f"Piper voice config does not exist: {model_config}")
        executable = shutil.which(self.executable)
        if executable is None:
            raise TTSError(f"Piper executable not found on PATH: {self.executable}")

        output_path = output_path.expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            executable,
            "--model", str(self.model_path),
            "--output_file", str(output_path),
            "--length_scale", str(self.length_scale),
            "--noise_scale", str(self.noise_scale),
            "--noise_w", str(self.noise_w_scale),
        ]
        try:
            subprocess.run(
                command,
                input=normalized,
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr or str(exc)
            raise TTSError(f"Piper synthesis failed: {detail[-1500:]}") from exc
        if not output_path.is_file() or output_path.stat().st_size < 44:
            raise TTSError("Piper did not create a valid WAV output")
        with output_path.open("rb") as audio_file:
            if audio_file.read(4) != b"RIFF":
                raise TTSError("Piper output is not a RIFF/WAV file")
        return SpeechResult(
            output_path=output_path,
            model_path=self.model_path,
            character_count=len(normalized),
        )


class MayaTTSProvider:
    """Synthesize one narration segment with Maya 2 Native in its own venv process."""

    def __init__(
        self,
        python_executable: str,
        *,
        voice: str = DEFAULT_MAYA_VOICE,
        model_id: str = DEFAULT_MAYA_MODEL_ID,
        language: str = "hi",
        worker_script: Path | None = None,
        max_seats: int = 1,
        timeout_seconds: int = 900,
    ) -> None:
        self.python_executable = str(python_executable).strip()
        if not self.python_executable:
            raise ValueError("Maya Python executable must be configured")
        self.voice = _validated_voice(voice)
        model = model_id.strip()
        if not model or model.startswith("-") or len(model) > 512:
            raise ValueError("Maya model id must be a non-empty model name or local path")
        self.model_id = model
        if not _LANGUAGE_PATTERN.fullmatch(language):
            raise ValueError("Maya language must be a lowercase language code such as 'hi'")
        self.language = language
        self.worker_script = (
            worker_script.expanduser().resolve()
            if worker_script is not None
            else Path(__file__).with_name("maya_tts_worker.py").resolve()
        )
        if max_seats < 1:
            raise ValueError("Maya max_seats must be at least 1")
        if timeout_seconds <= 0:
            raise ValueError("Maya timeout_seconds must be positive")
        self.max_seats = max_seats
        self.timeout_seconds = timeout_seconds

    def available(self) -> bool:
        return (
            shutil.which(self.python_executable) is not None
            and self.worker_script.is_file()
        )

    def synthesize(
        self,
        text: str,
        output_path: Path,
        *,
        voice: str | None = None,
    ) -> SpeechResult:
        """Write speech to WAV using an env-isolated Maya worker; never invokes a shell."""
        normalized = _normalized_speech_text(text)
        selected_voice = _validated_voice(voice) if voice is not None else self.voice
        if not self.worker_script.is_file():
            raise TTSError(f"Maya worker script does not exist: {self.worker_script}")
        executable = shutil.which(self.python_executable)
        if executable is None:
            raise TTSError(f"Maya Python executable not found: {self.python_executable}")

        output_path = output_path.expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.unlink(missing_ok=True)
        command = [
            executable,
            str(self.worker_script),
            "--model", self.model_id,
            "--voice", selected_voice,
            "--lang", self.language,
            "--max-seats", str(self.max_seats),
            "--output", str(output_path),
        ]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        try:
            subprocess.run(
                command,
                input=normalized,
                check=True,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise TTSError(f"Maya synthesis timed out after {self.timeout_seconds} seconds") from exc
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr or str(exc)
            raise TTSError(f"Maya synthesis failed: {detail[-1500:]}") from exc
        if not output_path.is_file() or output_path.stat().st_size < 44:
            raise TTSError("Maya did not create a valid WAV output")
        with output_path.open("rb") as audio_file:
            if audio_file.read(4) != b"RIFF":
                raise TTSError("Maya output is not a RIFF/WAV file")
        return SpeechResult(
            output_path=output_path,
            model_path=Path(self.model_id),
            character_count=len(normalized),
        )
