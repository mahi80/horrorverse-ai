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


## Vertical teaser export

Select the approved/highlight shots for a short-form teaser and pass only those
scenes to the vertical preset:

```python
from pathlib import Path
from horrorverse.ffmpeg import FFmpegRenderer, RenderScene

teaser = FFmpegRenderer().render_vertical_teaser(
    [
        RenderScene(Path("outputs/scene-03.png"), 3),
        RenderScene(Path("outputs/scene-07.mp4"), 4),
    ],
    Path("outputs/teaser-9x16.mp4"),
    soundtrack=Path("outputs/teaser-mix.wav"),
)
```

The preset creates 1080x1920 (9:16) H.264 output and uses center-crop
(`fit_mode="cover"`) to fill the portrait frame without letterboxing.
Review framing for each shot: center-crop can cut off faces or important
objects near the edges. The standard `render` method also supports
`fit_mode="contain"` (letterbox/pillarbox) and `fit_mode="cover"`.
