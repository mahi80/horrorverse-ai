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

def test_renderer_builds_crossfade_chain_with_timeline_offsets(tmp_path, monkeypatch):
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    first.touch()
    second.touch()
    output = tmp_path / "crossfade.mp4"
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)

    def fake_run(command, **kwargs):
        if command[0] == "ffmpeg":
            output.write_bytes(b"mp4")
            return type("Result", (), {"stdout": "", "stderr": ""})()
        return type(
            "Result", (), {
                "stdout": '{"format":{"duration":"3.5"},"streams":[{"width":1280,"height":720}]}',
                "stderr": "",
            }
        )()

    with patch("horrorverse.ffmpeg.subprocess.run", side_effect=fake_run) as run:
        renderer.render(
            [RenderScene(first, 2), RenderScene(second, 2)],
            output,
            width=1280,
            height=720,
            transition_seconds=0.5,
        )
    graph = run.call_args_list[0].args[0][run.call_args_list[0].args[0].index("-filter_complex") + 1]
    assert "xfade=transition=fade:duration=0.5:offset=1.5" in graph


def test_renderer_rejects_transition_longer_than_scene(tmp_path):
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    first.touch()
    second.touch()
    with pytest.raises(ValueError, match="shorter than every scene"):
        FFmpegRenderer().render(
            [RenderScene(first, 1), RenderScene(second, 2)],
            tmp_path / "out.mp4",
            transition_seconds=1,
        )


def test_renderer_ducks_soundtrack_around_fear_beat(tmp_path, monkeypatch):
    from horrorverse.fear_engine import FearBeat, FearType, VisualCue

    image = tmp_path / "scene.png"
    soundtrack = tmp_path / "music.wav"
    image.touch()
    soundtrack.touch()
    output = tmp_path / "fear.mp4"
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)

    def fake_run(command, **kwargs):
        if command[0] == "ffmpeg":
            output.write_bytes(b"mp4")
            return type("Result", (), {"stdout": "", "stderr": ""})()
        return type(
            "Result", (), {
                "stdout": '{"format":{"duration":"10.0"},"streams":[{"width":1280,"height":720}]}',
                "stderr": "",
            }
        )()

    beat = FearBeat(
        scene_number=1,
        offset_seconds=4,
        fear_type=FearType.SUDDEN_REVEAL,
        intensity=5,
        setup="A character hears breathing behind the locked door.",
        visual_event="A silhouette appears in the doorway.",
        visual_cue=VisualCue.SHADOW_REVEAL,
        audio_cue="cinematic_low_impact",
        silence_before_seconds=1,
        aftermath_seconds=2,
    )
    with patch("horrorverse.ffmpeg.subprocess.run", side_effect=fake_run) as run:
        renderer.render(
            [RenderScene(image, 10)],
            output,
            width=1280,
            height=720,
            soundtrack=soundtrack,
            fear_beats=[beat],
        )
    graph = run.call_args_list[0].args[0][run.call_args_list[0].args[0].index("-filter_complex") + 1]
    assert "volume=0.08:enable='between(t,3.000,6.800)'" in graph
    assert "[aout]" in graph


def test_renderer_rejects_fear_beat_outside_scene_timeline(tmp_path, monkeypatch):
    from horrorverse.fear_engine import FearBeat, FearType

    image = tmp_path / "scene.png"
    soundtrack = tmp_path / "music.wav"
    image.touch()
    soundtrack.touch()
    renderer = FFmpegRenderer()
    monkeypatch.setattr(renderer, "available", lambda: True)
    beat = FearBeat(
        scene_number=1,
        offset_seconds=9,
        duration_seconds=2,
        fear_type=FearType.SUDDEN_REVEAL,
        intensity=5,
        setup="A character hears breathing behind the locked door.",
        visual_event="A silhouette appears in the doorway.",
        audio_cue="cinematic_low_impact",
    )
    with pytest.raises(ValueError, match="exceeds scene"):
        renderer.render(
            [RenderScene(image, 10)],
            tmp_path / "out.mp4",
            soundtrack=soundtrack,
            fear_beats=[beat],
        )
