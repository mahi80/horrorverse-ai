# Horrorverse AI — Architecture

## Product goal
A local-first studio that turns a horror premise into a script, scene plan,
visual assets, narration, sound design, edited video, and platform-specific
exports. Human review is required before publishing.

## Pipeline
1. **Project intake** — premise, audience, runtime, language, rating, platforms.
2. **Story room** — outline, script, continuity bible, characters and locations.
3. **Storyboard** — numbered scenes with narration, visual prompts and timing.
4. **Asset generation** — image provider adapter; cache assets by prompt/model hash.
5. **Motion** — image-to-video adapter with shot duration and camera movement.
6. **Audio** — narration, ambience, music and mix; maintain separate stems.
7. **Assembly** — FFmpeg render, captions, aspect-ratio variants and thumbnails.
8. **Quality gate** — duration, audio peaks, black frames, subtitle checks and human approval.
9. **Distribution** — export packages first; official platform APIs only after explicit account setup.

## Local GPU strategy
The initial target is a 12 GB NVIDIA GPU. Do not assume every video model fits.
Use model adapters with capability checks, low-VRAM/offload options, quantization
where supported, and configurable resolution/frame count. Start with still-image
generation plus FFmpeg pan/zoom and short motion clips; make heavy video models
optional. CPU mode must still support API, planning and project management.

## Suggested components
- FastAPI service and typed Pydantic contracts.
- SQLite for local metadata in the first milestone; migrate to PostgreSQL only
  when multi-user/server deployment is required.
- Filesystem asset store with project-scoped directories.
- Background job queue abstraction; begin with an in-process development runner.
- Provider interfaces for LLM, image, video, TTS and music.
- FFmpeg for deterministic assembly and transcoding.

## Safety and reliability
- Keep credentials in environment variables or an OS secret store; never commit them.
- Validate uploads and restrict file paths to the configured output directory.
- Add per-project job states, retries, cancellation and structured logs.
- Respect copyright, likeness, platform terms and disclosure requirements.
- Never auto-publish: require a human approval step and explicit connected account.
