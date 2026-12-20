# WSL end-to-end acceptance checklist

Run this on the target Ubuntu 24.04 WSL machine after pulling the latest main branch. Do not mark a phase VERIFIED until the evidence below is captured.

## 1. Repository and base runtime

- [ ] git pull
- [ ] source .venv/bin/activate
- [ ] python --version
- [ ] ruff check .
- [ ] pytest -v
- [ ] nvidia-smi
- [ ] ffmpeg -version
- [ ] ffprobe -version
- [ ] pg_isready
- [ ] alembic upgrade head

Record versions, test counts and GPU memory. Do not include .env contents, access tokens or passwords.

## 2. Local model services

### Ollama
- [ ] Confirm Ollama is running at OLLAMA_BASE_URL.
- [ ] Run ollama list and confirm OLLAMA_MODEL is installed.
- [ ] Call GET /api/v1/capabilities.
- [ ] Generate one short Hindi story from the studio dashboard.
- [ ] Confirm story_package.json, characters and scenes persist after API restart.
- [ ] Confirm the story package starts pending and visual generation is blocked until approval.

### ComfyUI
- [ ] Confirm ComfyUI is running at COMFYUI_BASE_URL.
- [ ] Confirm COMFYUI_WORKFLOW_PATH exists and is an exported API-format graph.
- [ ] Replace the sample SDXL checkpoint placeholder with the exact locally installed checkpoint filename.
- [ ] Verify the checkpoint license and intended-use rights.
- [ ] Queue one scene visual from the dashboard.
- [ ] Wait for ComfyUI history to show an output image, import it, preview it and approve it.
- [ ] Confirm unapproved or checksum-modified images cannot enter the final render timeline.

### Piper
- [ ] Confirm the Piper executable is on PATH.
- [ ] Confirm PIPER_MODEL_PATH points to a local ONNX voice and its adjacent .onnx.json config exists.
- [ ] Verify the voice's language, Hindi pronunciation quality and commercial-use license.
- [ ] Generate a short Hindi voice preview.
- [ ] Generate the project narration track; inspect every scene WAV and the mixed track.
- [ ] Approve the narration asset before final rendering.

## 3. Media acceptance

- [ ] Render a short 16:9 episode master.
- [ ] Play it in the dashboard; verify narration is audible and not clipped.
- [ ] Render a 9:16 teaser.
- [ ] Verify it excludes the earliest suspense payoff, includes Hindi captions and the final YouTube CTA, and uses approved narration only.
- [ ] Confirm the SRT is UTF-8 and timed correctly.
- [ ] Run ffprobe on both MP4s; record dimensions, duration, video codec, audio codec and audio stream count.
- [ ] Inspect playback on a mobile device or emulator for caption readability and safe audio levels.

## 4. Social account readiness (do not publish during acceptance)

- [ ] Identify the YouTube channel that will own the full episode.
- [ ] Confirm the Facebook Page that will publish Reels.
- [ ] Confirm Instagram is a Business or Creator account linked to that Page.
- [ ] Create Google/Meta developer apps only when the account owner is ready to authorize them.
- [ ] Never paste client secrets, access tokens or refresh tokens into chat, GitHub issues or commits.

## Evidence to report

Return:
- Commit SHA tested.
- Python, FFmpeg, FFprobe, PostgreSQL, GPU/VRAM versions.
- Ruff result and pytest count.
- Ollama model name and generation latency.
- ComfyUI workflow/checkpoint name, generation time and VRAM peak.
- Piper voice name, license/source and pronunciation review result.
- Master/teaser FFprobe metadata and playback observations.
- Any failing step with sanitized logs.

Do not mark Phase 2, 4, 5, 6 or 7 VERIFIED if the corresponding real local inference/playback test has not passed.
