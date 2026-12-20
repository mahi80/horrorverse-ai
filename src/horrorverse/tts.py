"""Local Piper text-to-speech adapter; model weights are user-managed."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class TTSError(RuntimeError):
    """Raised when local speech synthesis cannot produce a valid WAV file."""


@dataclass(frozen=True)
class SpeechResult:
    output_path: Path
    model_path: Path
    character_count: int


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
        normalized = text.strip()
        if not normalized:
            raise ValueError("Speech text cannot be empty")
        if len(normalized) > 5000:
            raise ValueError("Speech text cannot exceed 5000 characters")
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
