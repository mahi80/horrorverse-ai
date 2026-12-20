# HORRORVERSE AI Fear Engine

The Fear Engine turns story direction into explicit, reviewable scene-relative
`FearBeat` instructions. It is a creative production tool, not a promise that
viewers will experience a particular physiological or emotional response.

## Extreme cinematic preset (5)

The default `StoryPackage.fear_profile` uses preset 5,
`extreme_cinematic`. Ollama is instructed to vary suspense, false scares,
sudden reveals, psychological dread and emotional reveals. Each beat specifies:

- Scene number and offset in seconds.
- Fear type and intensity (1–5).
- Narrative setup and visual event.
- A constrained visual cue (hard cut, micro push-in, shadow reveal, focus pull,
  or hold on empty frame).
- Audio cue label, silence-before interval, event duration and aftermath.
- Mandatory human approval.

Preset limits are enforced against total episode duration: no more than five
beats per minute and no beat intensity above the selected preset. Every beat
must remain attached to a valid scene and fit within its duration. The generated
story remains a draft until a human reviews/approves it.

## FFmpeg integration

Pass the approved beats to `FFmpegRenderer.render(..., fear_beats=...)`.
When a soundtrack is present, the renderer ducks that background track to 8%
from the configured silence-before interval through the aftermath. This creates
a controlled quiet window around the scare. It does not synthesize a loud
impact, insert an image, or generate a strobe. The `audio_cue` and `visual_cue`
are production instructions for downstream sound/image selection; the renderer
currently applies the soundtrack ducking cue only.

Example:

```python
from pathlib import Path
from horrorverse.ffmpeg import FFmpegRenderer, RenderScene
from horrorverse.story import StoryPackage

episode = StoryPackage.model_validate_json(Path("episode.json").read_text("utf-8"))
# Pass only beats whose review has been explicitly recorded by the studio.
reviewed_beats = episode.fear_profile.beats  # illustrative after human review
FFmpegRenderer().render(
    [RenderScene(Path("scene-01.png"), 60)],
    Path("episode-master.mp4"),
    soundtrack=Path("ambience.wav"),
    fear_beats=reviewed_beats,
)
```

The example assumes the studio has separately recorded reviewer approval; the
boolean indicates that approval is required, not that it has already occurred.

## Mobile playback API

- `GET /api/v1/playback/safety-defaults` returns conservative defaults.
- `POST /api/v1/playback/preferences` validates viewer preferences and returns
  the effective playback policy.

Controls include sound, optional vibration/haptics, reduced motion,
photosensitivity-safe mode, sudden-reveal opt-out and an audio peak ceiling.
The server always disables flash/strobe effects, never forces full volume, caps
the reported peak at 0.85, and requires explicit opt-in for haptics. Device
accessibility settings must also be respected by the eventual mobile player.
These endpoints are policy/configuration APIs; a complete studio/mobile UI and
actual device haptics integration remain future work.

## Safety and production rules

- Extreme cinematic refers to narrative intensity only. It never overrides
  viewer settings, hearing safety, accessibility settings or human review.
- No strobe, flashing-frame sequences, forced volume spikes or autoplay haptics.
- Keep sudden reveals optional and provide a reduced-motion path.
- Mixes should use controlled dynamics and never exceed the configured output
  ceiling; validate actual encoded audio loudness/true peak before release.
- Clearly label intense horror content and allow viewers to leave or reduce
  intensity at any time.
- Test on headphones and mobile speakers at ordinary listening levels.


## Visual scare-frame generation with ComfyUI

`horrorverse.fear_visuals.FearVisualGenerator` composes a visual prompt
from the FearBeat event, scene visual prompt, shot cue and the declared
characters' appearance traits. It patches an exported ComfyUI API workflow
using explicit positive/negative/seed placeholders and queues still-image
generation. The returned history is normalized into ComfyUI image references.
See `docs/COMFYUI_VIDEO_BACKENDS.md` for the workflow template and example.

This produces a continuity-aware still frame, not a completed animated scare.
Managed-asset ingestion, approval persistence, motion/video generation and
automatic timeline attachment remain future work. A human must review each
generated frame before it is used in an export.


## Managed assets, review and episode assembly

ComfyUI image references can be imported through
`POST /api/v1/projects/{project_id}/assets/import-comfyui`. The server reads
only files under `COMFYUI_OUTPUT_DIR` (default `~/ComfyUI/output`), accepts
raster image extensions, enforces a 50 MB limit, protects against path
traversal, and copies each frame into
`OUTPUT_DIR/projects/{project_id}/assets`. Each import creates a new immutable
per-scene version with a SHA-256 checksum and `review_status=pending`.

Use `GET /api/v1/projects/{project_id}/assets` to list versions and
`PATCH /api/v1/projects/{project_id}/assets/{asset_id}/review` to record a
reviewer decision. Approval is stored in the existing asset metadata JSON;
no database migration is required.

`GET /api/v1/projects/{project_id}/render-timeline` returns the ordered
scene timeline using the newest approved frame for each scene. It fails closed
when a scene lacks approval, the file is missing, or its checksum has changed.
Render the approved frames synchronously for local development:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/projects/1/render-approved \
  -H 'Content-Type: application/json' \
  -d '{"width":1920,"height":1080,"fps":24,"fit_mode":"cover"}'
```

The master is written to
`OUTPUT_DIR/projects/{project_id}/exports/episode-master.mp4`. The endpoint
runs FFmpeg in the API request; long production renders should use the
persistent render worker instead. The gallery UI, full approval audit trail,
and end-to-end ComfyUI/FFmpeg workstation acceptance remain outstanding.
