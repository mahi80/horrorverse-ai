"""Real FFmpeg/FFprobe playback-container integration tests."""
import json
import shutil
import subprocess

import pytest

from horrorverse.audio import AudioSegment, mix_scene_audio
from horrorverse.fear_engine import FearBeat, FearType, VisualCue
from horrorverse.ffmpeg import FFmpegRenderer, RenderScene
from horrorverse.multilingual import SubtitleCue, mux_bilingual_mp4, write_srt

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg and FFprobe are required for media integration tests",
)


def _run(*args):
    subprocess.run(args, check=True, capture_output=True, text=True)


def _probe(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         (
             "format=duration:stream=codec_type,width,height:stream_disposition=default"
             ":stream_tags=language,title"
         ),
         "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)


def _make_fixture_media(tmp_path):
    image = tmp_path / "scene.png"
    _run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "color=c=0x202040:s=320x240:d=1",
         "-frames:v", "1", str(image))
    hindi_audio = tmp_path / "hindi.wav"
    english_audio = tmp_path / "english.wav"
    for path, frequency in ((hindi_audio, "440"), (english_audio, "660")):
        _run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-f", "lavfi", "-i", f"sine=frequency={frequency}:duration=1",
             "-c:a", "pcm_s16le", str(path))
    return image, hindi_audio, english_audio


def test_ffmpeg_renderer_creates_playable_mp4_with_soundtrack(tmp_path):
    image, hindi_audio, _ = _make_fixture_media(tmp_path)
    output = tmp_path / "episode.mp4"
    result = FFmpegRenderer().render(
        [RenderScene(image, 1.0)], output, width=320, height=240,
        fps=12, soundtrack=hindi_audio, crf=30,
    )
    streams = _probe(output)["streams"]
    assert result.output_path == output.resolve()
    assert (result.width, result.height) == (320, 240)
    assert 0.8 <= result.duration_seconds <= 1.3
    assert any(stream["codec_type"] == "video" for stream in streams)
    assert any(stream["codec_type"] == "audio" for stream in streams)


def test_bilingual_mp4_contains_two_audio_and_two_subtitle_tracks(tmp_path):
    image, hindi_audio, english_audio = _make_fixture_media(tmp_path)
    base_video = tmp_path / "base.mp4"
    FFmpegRenderer().render(
        [RenderScene(image, 1.0)], base_video, width=320, height=240,
        fps=12, crf=30,
    )
    hindi_srt = write_srt(
        [SubtitleCue(0, 0.9, "दरवाज़ा अपने आप खुल गया।")], tmp_path / "hindi.srt"
    )
    english_srt = write_srt(
        [SubtitleCue(0, 0.9, "The door opened by itself.")], tmp_path / "english.srt"
    )
    output = mux_bilingual_mp4(
        base_video, hindi_audio, english_audio, hindi_srt, english_srt,
        tmp_path / "bilingual.mp4",
    )
    streams = _probe(output)["streams"]
    audio = [stream for stream in streams if stream["codec_type"] == "audio"]
    subtitles = [stream for stream in streams if stream["codec_type"] == "subtitle"]
    assert len(audio) == 2
    assert len(subtitles) == 2
    assert [s.get("tags", {}).get("language") for s in audio] == ["hin", "eng"]
    assert [s.get("tags", {}).get("language") for s in subtitles] == ["hin", "eng"]
    assert audio[0].get("disposition", {}).get("default", 0) == 1


def test_vertical_teaser_renders_portrait_video(tmp_path):
    image, _, _ = _make_fixture_media(tmp_path)
    output = tmp_path / "teaser-vertical.mp4"
    result = FFmpegRenderer().render_vertical_teaser(
        [RenderScene(image, 1.0)], output, fps=12, crf=30
    )
    streams = _probe(output)["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    assert (result.width, result.height) == (1080, 1920)
    assert (video["width"], video["height"]) == (1080, 1920)
    assert 0.8 <= result.duration_seconds <= 1.3



def test_crossfade_render_produces_expected_overlapped_duration(tmp_path):
    image, _, _ = _make_fixture_media(tmp_path)
    output = tmp_path / "crossfade.mp4"
    result = FFmpegRenderer().render(
        [RenderScene(image, 1.0), RenderScene(image, 1.0)],
        output,
        width=320,
        height=240,
        fps=12,
        crf=30,
        transition_seconds=0.2,
    )
    assert 1.65 <= result.duration_seconds <= 1.95
    streams = _probe(output)["streams"]
    assert any(stream["codec_type"] == "video" for stream in streams)


def test_scene_audio_mix_produces_playable_timed_track(tmp_path):
    _, hindi_audio, english_audio = _make_fixture_media(tmp_path)
    output = mix_scene_audio(
        [
            AudioSegment(hindi_audio, 0.0, 1.0, 0.8),
            AudioSegment(english_audio, 1.2, 1.0, 0.6),
        ],
        tmp_path / "scene-mix.m4a",
        total_duration_seconds=2.5,
        soundtrack=hindi_audio,
        soundtrack_volume=0.1,
    )
    metadata = _probe(output)
    assert 2.3 <= float(metadata["format"]["duration"]) <= 2.8
    assert any(stream["codec_type"] == "audio" for stream in metadata["streams"])



def test_fear_beat_audio_ducking_produces_playable_episode(tmp_path):
    image, soundtrack, _ = _make_fixture_media(tmp_path)
    beat = FearBeat(
        scene_number=1,
        offset_seconds=0.3,
        duration_seconds=0.2,
        fear_type=FearType.SUDDEN_REVEAL,
        intensity=5,
        setup="The character hears a whisper from the empty corridor.",
        visual_event="A silhouette is revealed behind the character.",
        visual_cue=VisualCue.SHADOW_REVEAL,
        audio_cue="cinematic_low_impact",
        silence_before_seconds=0.1,
        aftermath_seconds=0.2,
    )
    output = tmp_path / "fear-engine.mp4"
    result = FFmpegRenderer().render(
        [RenderScene(image, 1.0)],
        output,
        width=320,
        height=240,
        fps=12,
        soundtrack=soundtrack,
        crf=30,
        fear_beats=[beat],
    )
    streams = _probe(output)["streams"]
    assert 0.8 <= result.duration_seconds <= 1.3
    assert any(stream["codec_type"] == "audio" for stream in streams)



def test_vertical_teaser_burns_hindi_srt_captions(tmp_path):
    image, narration, _ = _make_fixture_media(tmp_path)
    captions = write_srt(
        [SubtitleCue(0.0, 0.9, "दरवाज़ा अपने आप खुल गया।")],
        tmp_path / "captions-hi.srt",
    )
    output = tmp_path / "captioned-teaser.mp4"
    result = FFmpegRenderer().render_vertical_teaser(
        [RenderScene(image, 1.0)],
        output,
        fps=12,
        crf=30,
        subtitle_path=captions,
        narration_track=narration,
    )
    assert result.output_path.is_file()
    assert (result.width, result.height) == (1080, 1920)
    streams = _probe(output)["streams"]
    assert any(stream["codec_type"] == "video" for stream in streams)
    assert any(stream["codec_type"] == "audio" for stream in streams)



def test_renderer_mixes_narration_and_background_music(tmp_path):
    image, narration, soundtrack = _make_fixture_media(tmp_path)
    output = tmp_path / "narrated-episode.mp4"
    result = FFmpegRenderer().render(
        [RenderScene(image, 1.0)],
        output,
        width=320,
        height=240,
        fps=12,
        soundtrack=soundtrack,
        narration_track=narration,
        crf=30,
    )
    streams = _probe(output)["streams"]
    assert result.output_path.is_file()
    assert len([stream for stream in streams if stream["codec_type"] == "audio"]) == 1


def test_renderer_trims_audio_longer_than_scene_timeline(tmp_path):
    image, _, _ = _make_fixture_media(tmp_path)
    long_narration = tmp_path / "long-narration.wav"
    _run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
         "-c:a", "pcm_s16le", str(long_narration))
    output = tmp_path / "trimmed-teaser.mp4"
    result = FFmpegRenderer().render_vertical_teaser(
        [RenderScene(image, 1.0)],
        output,
        fps=12,
        crf=30,
        narration_track=long_narration,
    )
    assert 0.8 <= result.duration_seconds <= 1.3
    streams = _probe(output)["streams"]
    assert any(stream["codec_type"] == "video" for stream in streams)
    assert any(stream["codec_type"] == "audio" for stream in streams)

