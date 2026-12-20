import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from horrorverse.tts import MayaTTSProvider, PiperTTSProvider, TTSError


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


def _maya_worker(tmp_path):
    script = tmp_path / "maya_tts_worker.py"
    script.write_text("# placeholder", encoding="utf-8")
    return script


def test_maya_validates_text_and_voice_arguments(tmp_path):
    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=_maya_worker(tmp_path))
    with pytest.raises(ValueError, match="cannot be empty"):
        provider.synthesize("   ", tmp_path / "speech.wav")
    with pytest.raises(ValueError, match="5000"):
        provider.synthesize("x" * 5001, tmp_path / "speech.wav")
    with pytest.raises(ValueError, match="voice"):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav", voice="bad;voice")
    with pytest.raises(ValueError, match="Python executable"):
        MayaTTSProvider("   ", worker_script=_maya_worker(tmp_path))


def test_maya_synthesizes_with_voice_selection_without_shell(tmp_path, monkeypatch):
    script = _maya_worker(tmp_path)
    output = tmp_path / "nested" / "speech.wav"
    provider = MayaTTSProvider(
        "/opt/maya/bin/python",
        voice="Vasant",
        worker_script=script,
        timeout_seconds=120,
    )
    monkeypatch.setattr(
        "horrorverse.tts.shutil.which",
        lambda _: "/opt/maya/bin/python",
    )
    commands = []

    def fake_run(command, **kwargs):
        commands.append((command, kwargs))
        assert command[0] == "/opt/maya/bin/python"
        assert command[1] == str(script.resolve())
        assert kwargs["input"] == "रात की घंटी बजी।"
        assert kwargs["check"] is True
        assert kwargs["text"] is True
        assert kwargs["timeout"] == 120
        assert kwargs["env"]["PYTHONUTF8"] == "1"
        assert "shell" not in kwargs
        target = Path(command[command.index("--output") + 1])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"RIFF" + b"\x00" * 40)

    with patch("horrorverse.tts.subprocess.run", side_effect=fake_run):
        default_result = provider.synthesize("  रात की घंटी बजी।  ", output)
        malini_result = provider.synthesize(
            "  रात की घंटी बजी।  ", tmp_path / "malini.wav", voice="Malini"
        )
    first_command, first_kwargs = commands[0]
    second_command, _ = commands[1]
    assert first_command[first_command.index("--voice") + 1] == "Vasant"
    assert first_command[first_command.index("--lang") + 1] == "hi"
    assert first_command[first_command.index("--max-seats") + 1] == "1"
    assert second_command[second_command.index("--voice") + 1] == "Malini"
    assert first_kwargs["input"] == "रात की घंटी बजी।"
    assert default_result.output_path == output.resolve()
    assert malini_result.output_path == (tmp_path / "malini.wav").resolve()
    assert default_result.character_count == len("रात की घंटी बजी।")


def test_maya_requires_python_and_worker_script(tmp_path, monkeypatch):
    script = _maya_worker(tmp_path)
    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=script)
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: None)
    assert provider.available() is False
    with pytest.raises(TTSError, match="Python executable not found"):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")

    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=tmp_path / "missing.py")
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/opt/maya/bin/python")
    assert provider.available() is False
    with pytest.raises(TTSError, match="worker script does not exist"):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")


def test_maya_wraps_process_failure_and_timeout(tmp_path, monkeypatch):
    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=_maya_worker(tmp_path))
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/opt/maya/bin/python")
    with (
        patch(
            "horrorverse.tts.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, ["python"], stderr="CUDA out of memory"),
        ),
        pytest.raises(TTSError, match="CUDA out of memory"),
    ):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")
    with (
        patch(
            "horrorverse.tts.subprocess.run",
            side_effect=subprocess.TimeoutExpired(["python"], timeout=900),
        ),
        pytest.raises(TTSError, match="timed out"),
    ):
        provider.synthesize("नमस्ते", tmp_path / "speech.wav")


def test_maya_rejects_invalid_output_wav(tmp_path, monkeypatch):
    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=_maya_worker(tmp_path))
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/opt/maya/bin/python")
    output = tmp_path / "speech.wav"

    def fake_run(command, **kwargs):
        output.write_bytes(b"not-a-riff" + b"\x00" * 40)

    with (
        patch("horrorverse.tts.subprocess.run", side_effect=fake_run),
        pytest.raises(TTSError, match="not a RIFF/WAV"),
    ):
        provider.synthesize("नमस्ते", output)


def test_maya_availability_requires_python_and_worker_script(tmp_path, monkeypatch):
    provider = MayaTTSProvider("/opt/maya/bin/python", worker_script=_maya_worker(tmp_path))
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: None)
    assert provider.available() is False
    monkeypatch.setattr("horrorverse.tts.shutil.which", lambda _: "/opt/maya/bin/python")
    assert provider.available() is True
