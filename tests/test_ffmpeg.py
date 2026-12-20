import subprocess
from unittest.mock import patch

import pytest

from horrorverse.ffmpeg import FFmpegRenderer, RenderError, RenderScene


def test_renderer_requires_scenes(tmp_path):
    with pytest.raises(ValueError, match="At least one scene"):
        FFmpegRenderer().render([], tmp_path / "out.mp4")


def test_renderer_validates_even_dimensions(tmp_path):
    image = tmp_path / "scene.png"
    image.touch()
    with pytest.raises(ValueError, match="even numbers"):
        FFmpegRenderer().render([RenderScene(image, 2)], tmp_path / "out.mp4", width=1279)


def test_renderer_rejects_missing_scene(tmp_path):
    with pytest.raises(FileNotFoundError):
        FFmpegRenderer().render(
            [RenderScene(tmp_path / "missing.png", 2)], tmp_path / "out.mp4"
        )


def test_renderer_builds_command_and_validates_probe(tmp_path, monkeypatch):
    image = tmp_path / "scene.png"
    image.touch()
    output = tmp_path / "episode.mp4"
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)

    def fake_run(command, **kwargs):
        if command[0] == "ffmpeg":
            output.write_bytes(b"mp4")
            return type("Result", (), {"stdout": "", "stderr": ""})()
        return type(
            "Result", (), {
                "stdout": '{"format":{"duration":"2.0"},"streams":[{"width":1280,"height":720}]}',
                "stderr": "",
            }
        )()

    with patch("horrorverse.ffmpeg.subprocess.run", side_effect=fake_run) as run:
        result = renderer.render(
            [RenderScene(image, 2)], output, width=1280, height=720
        )
    assert result.duration_seconds == 2
    assert (result.width, result.height) == (1280, 720)
    assert "-filter_complex" in run.call_args_list[0].args[0]


def test_renderer_wraps_ffmpeg_failure(tmp_path, monkeypatch):
    image = tmp_path / "scene.png"
    image.touch()
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)
    with (
        patch(
            "horrorverse.ffmpeg.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, ["ffmpeg"], stderr="bad media"),
        ),
        pytest.raises(RenderError, match="bad media"),
    ):
        renderer.render([RenderScene(image, 2)], tmp_path / "out.mp4")


def test_renderer_cover_mode_uses_crop_filter(tmp_path, monkeypatch):
    image = tmp_path / "scene.png"
    image.touch()
    output = tmp_path / "portrait.mp4"
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)

    def fake_run(command, **kwargs):
        if command[0] == "ffmpeg":
            output.write_bytes(b"mp4")
            return type("Result", (), {"stdout": "", "stderr": ""})()
        return type(
            "Result", (), {
                "stdout": '{"format":{"duration":"2.0"},"streams":[{"width":1080,"height":1920}]}',
                "stderr": "",
            }
        )()

    with patch("horrorverse.ffmpeg.subprocess.run", side_effect=fake_run) as run:
        result = renderer.render(
            [RenderScene(image, 2)], output, width=1080, height=1920, fit_mode="cover"
        )
    command = run.call_args_list[0].args[0]
    filter_graph = command[command.index("-filter_complex") + 1]
    assert "crop=1080:1920" in filter_graph
    assert (result.width, result.height) == (1080, 1920)


def test_renderer_rejects_unknown_fit_mode(tmp_path):
    image = tmp_path / "scene.png"
    image.touch()
    with pytest.raises(ValueError, match="fit_mode"):
        FFmpegRenderer().render(
            [RenderScene(image, 2)], tmp_path / "out.mp4", fit_mode="stretch"
        )
