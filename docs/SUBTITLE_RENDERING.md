# Subtitle burn-in

## HORRORVERSE teaser caption default

The Hindi story and Piper narration remain in Hindi, but the default 9:16 social
teaser captions are **English (Latin script)** for the primarily Hindi-speaking
audience. During teaser rendering, the configured local Ollama model translates
only the selected, spoiler-safe narration lines into short English subtitle
cues. The SRT is saved as `social-teaser.en.srt`; the final card reads
"Watch the full story on YouTube". The renderer rejects empty or Devanagari
translations rather than silently producing Hindi-script captions.

This translation uses the already configured local Ollama model and does not
require an external translation API. If Ollama is unavailable or cannot return
valid English captions, the teaser request fails instead of falling back to
Devanagari. The full-episode master remains clean; teaser captions are burned
into the vertical derivative.

Use `horrorverse.subtitles.burn_subtitles` when a platform needs captions
permanently visible in the picture. The input SRT is UTF-8. For English teaser captions, use an installed Latin-script sans-serif font; install a Devanagari-capable font only for projects that explicitly export Hindi-script subtitles.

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
