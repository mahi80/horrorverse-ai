# Story realism and social campaign workflow

## Story generation standard

The structured story package now includes a `narrative_quality` object:

- `realism`: setting details, everyday behaviours, human motives, consistent supernatural rules, and evidence/ambiguity.
- `suspense_beats`: a viewer question, planted clue, escalation, later payoff scene and reveal strength.
- Scene references are validated against the episode scene list; a payoff must occur after the setup.

Ollama prompts require believable dialogue, locally plausible routines and geography, rational character decisions with incomplete information, fair clues, delayed confirmation and earned payoffs. Horror remains explicitly fictional; never describe an invented story as a verified true event. Review model output for cultural and procedural accuracy before production.

## Generate a cross-platform campaign

After the full YouTube episode has been rendered and uploaded (or staged as unlisted), use its canonical URL with the approved structured story package:

```http
POST /api/v1/social-campaign/preview
Content-Type: application/json

{
  "story_package": { "...": "complete StoryPackage JSON" },
  "canonical_episode_url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "hashtags": ["HindiHorror", "PsychologicalHorror"]
}
```

The response contains:
- A five-shot, 30-second vertical teaser plan with hook, grounded setup, clue, cliffhanger and end card.
- Platform-specific titles, captions, hashtags and calls to action.
- A common canonical full-episode URL.

The Facebook Reel and YouTube Short include the direct YouTube URL. Instagram captions should not be treated as clickable links: place the exact same episode URL in the profile bio link and direct viewers there. The teaser should create a question, not reveal the climax. Always include the fictional-content disclosure.

## Render an actual vertical teaser

Once the project has at least two approved pre-payoff scene frames, render a 9:16 MP4:

```http
POST /api/v1/projects/{project_id}/render-social-teaser
Content-Type: application/json

{
  "story_package": { "...": "complete StoryPackage JSON" },
  "max_duration_seconds": 30,
  "fps": 30
}
```

The renderer selects the newest approved image for each eligible scene, verifies its checksum, excludes suspense payoff scenes, and caps the timeline at 15–60 seconds (30 seconds by default). It also writes UTF-8 Hindi SRT captions from the selected scenes' narration, reserves the final three seconds for a YouTube click-through CTA, and burns them into the MP4 using FFmpeg's subtitles filter. It fails closed if a required frame is unapproved, missing or modified. Outputs are written to `outputs/projects/{project_id}/exports/social-teaser.mp4` and `social-teaser.hi.srt`.

This render is a visual assembly from approved still frames with timed Hindi story captions. It does not yet generate narration audio or music, render the five-shot campaign end card, or create platform-specific variants. It uses the existing 1080×1920 FFmpeg renderer.

## Local narration provider

The first local TTS adapter is Piper. Configure a local executable on PATH and a voice pair consisting of `.onnx` weights plus the matching `.onnx.json` config. The adapter writes WAV files and does not download voices. A local preview is exposed at `POST /api/v1/voice/preview`; configure `PIPER_MODEL_PATH` and optionally `PIPER_EXECUTABLE` in the ignored local `.env`. Voice models are not included in the repository or installer. Before production use, verify that the selected Hindi voice exists, its pronunciation is acceptable, its license permits the intended use, and its runtime works on the target machine. This adapter is a synthesis primitive; the studio does not yet automatically generate per-scene narration/dialogue or mix it into the teaser.

## Official publishing integrations

The publishing coordinator requires explicit approval for each post and a configured provider adapter. It deliberately fails closed when approval is missing or a platform is not connected.

- **YouTube:** Google OAuth 2.0 and YouTube Data API v3 upload scope. Upload the full master, set metadata and thumbnail, then record the returned video ID/URL.
- **Facebook:** a Page access token and the appropriate Page publishing permissions. Publish the Reel and retain its remote ID.
- **Instagram:** an eligible professional (Business or Creator) account linked to a Facebook Page, Meta permissions and a publicly accessible media URL for Reel publishing. A personal consumer account is not supported by this API flow.

Keep OAuth credentials and refresh tokens outside Git, encrypted at rest in the eventual deployment, and never expose them in API responses or logs. Posting stays disabled until each official OAuth flow, account permission check, upload and post-status check is implemented and tested. No account is connected by this code alone.

## Current scope boundary

This increment generates the story-quality structure and campaign copy/shot plan, and now renders a spoiler-aware 9:16 visual teaser from approved stills. It does not yet burn in teaser text/voiceover, host media publicly for Meta, complete OAuth, upload posts or retrieve analytics.
