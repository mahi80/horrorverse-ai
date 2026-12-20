# Scene transitions

The FFmpeg renderer supports an optional video crossfade between consecutive
scenes. The default remains a hard cut so existing renders are unchanged.

```python
from pathlib import Path
from horrorverse.ffmpeg import FFmpegRenderer, RenderScene

FFmpegRenderer().render(
    [
        RenderScene(Path("assets/scene-01.png"), 6),
        RenderScene(Path("assets/scene-02.png"), 7),
        RenderScene(Path("assets/scene-03.mp4"), 5),
    ],
    Path("renders/episode.mp4"),
    transition_seconds=0.4,
)
```

The overlap shortens the total output by one transition duration per boundary.
The transition must be shorter than every scene and requires at least two scenes.
Use restrained durations for horror pacing; keep hard cuts for intentional
shock edits. The current implementation uses FFmpeg's `xfade=fade` transition.
