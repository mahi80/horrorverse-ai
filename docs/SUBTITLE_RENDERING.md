# Subtitle burn-in

Use `horrorverse.subtitles.burn_subtitles` when a platform needs captions
permanently visible in the picture. The input SRT is UTF-8; install a Devanagari
font such as Noto Sans Devanagari on Ubuntu for reliable Hindi glyph rendering.

```python
from pathlib import Path
from horrorverse.subtitles import burn_subtitles

burn_subtitles(
    Path("outputs/episode.mp4"),
    Path("outputs/english.srt"),
    Path("outputs/episode-captioned.mp4"),
    font_name="Noto Sans",
    font_size=26,
)
```

This requires an FFmpeg build with the `subtitles`/libass filter. The helper
re-encodes video and copies audio. Keep the original clean master and create
caption-burned derivatives; do not burn subtitles into the only master when
selectable caption tracks are required.
