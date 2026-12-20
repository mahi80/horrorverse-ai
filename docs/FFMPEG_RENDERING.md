# FFmpeg Rendering (Phase 6 foundation)

The first renderer implementation assembles an ordered list of approved local
scene images or video clips into an H.264 MP4. It uses argument arrays (never a
shell), normalizes dimensions/frame rate/pixel format, optionally adds one
soundtrack, and validates the resulting file with FFprobe.

## Python usage

```python
from pathlib import Path
from horrorverse.ffmpeg import FFmpegRenderer, RenderScene

result = FFmpegRenderer().render(
    [
        RenderScene(Path("outputs/scene-01.png"), 5),
        RenderScene(Path("outputs/scene-02.mp4"), 7),
    ],
    Path("outputs/episode.mp4"),
    width=1920,
    height=1080,
    fps=24,
    soundtrack=Path("outputs/mix.wav"),  # optional
)
print(result)
```

Install FFmpeg and FFprobe with the Ubuntu bootstrap. The renderer does not
generate images, synthesize audio, download model weights, or publish content.
Subtitles, per-scene audio tracks, transitions, vertical teaser selection, and
persistent render jobs remain follow-up work. Run `pytest` and `ruff check .`
after pulling. A real render smoke test still needs to be run on the target WSL
machine with representative media.
