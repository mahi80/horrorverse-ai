# Scene-level audio mixing

`horrorverse.audio.mix_scene_audio` builds one timed AAC mix from scene-relative
audio clips and optional looping background music. Each segment has an explicit
timeline start, duration, and linear volume multiplier. Background music has an
independent volume control; a final limiter helps prevent peaks above the target.

```python
from pathlib import Path
from horrorverse.audio import AudioSegment, mix_scene_audio

mix_scene_audio(
    [
        AudioSegment(Path("assets/scene-01-dialogue.wav"), 0, 8.0, 1.0),
        AudioSegment(Path("assets/scene-02-scream.wav"), 12.5, 2.0, 0.7),
    ],
    Path("renders/episode-mix.m4a"),
    total_duration_seconds=60,
    soundtrack=Path("assets/ambience.wav"),
    soundtrack_volume=0.12,
)
```

The helper does not infer scene timing or automatically duck music under speech.
Supply timeline positions from the approved edit. Keep original audio assets
unchanged so a mix can be regenerated. FFmpeg and an audio-capable input codec
are required.
