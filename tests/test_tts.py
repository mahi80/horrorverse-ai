import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from horrorverse.tts import PiperTTSProvider, TTSError


def test_piper_rejects_empty_or_oversized_text(tmp_path):
    provider = PiperTTSProvider(tmp_path / "voice.onnx")
    with pytest.raises(ValueError, match="cannot be empty"):
        provider.synthesize("   ", tmp_path / "speech.wav")
    with pytest.raises(ValueError, match="5000"):
        provider.synthesize("x" * 5001, tmp_path / "speech.wav")


def test_piper_requires_model_and_voice_config(tmp_path):
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"model-placeholder")
    provider = PiperTTSProvider(model)
    with pytest.raises(TTSError, match="voice config does not exist"):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")


def test_piper_synthesizes_to_wav_without_shell(tmp_path, monkeypatch):
    model = tmp_path / "hi_IN-voice.onnx"
    model.write_bytes(b"model-placeholder")
    Path(f"{model}.json").write_text("{}", encoding="utf-8")
    output = tmp_path / "nested" / "speech.wav"
    provider = PiperTTSProvider(model, executable="piper")
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/usr/bin/piper")

    def fake_run(command, **kwargs):
        assert command[0] == "/usr/bin/piper"
        assert "--model" in command
        assert kwargs["input"] == "दरवाज़ा खुला।"
        assert kwargs["text"] is True
        assert kwargs["check"] is True
        assert "shell" not in kwargs
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"RIFF" + b"\x00" * 40)

    with patch("horrorverse.tts.subprocess.run", side_effect=fake_run):
        result = provider.synthesize("  दरवाज़ा खुला।  ", output)
    assert result.output_path == output.resolve()
    assert result.character_count == len("दरवाज़ा खुला।")


def test_piper_wraps_process_failure(tmp_path, monkeypatch):
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"model-placeholder")
    Path(f"{model}.json").write_text("{}", encoding="utf-8")
    provider = PiperTTSProvider(model)
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/usr/bin/piper")
    with (
        patch(
            "horrorverse.tts.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, ["piper"], stderr="bad model"),
        ),
        pytest.raises(TTSError, match="bad model"),
    ):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")



def test_piper_availability_requires_executable_and_voice_config(tmp_path, monkeypatch):
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"model")
    provider = PiperTTSProvider(model)
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/usr/bin/piper")
    assert provider.available() is False
    Path(f"{model}.json").write_text("{}", encoding="utf-8")
    assert provider.available() is True
