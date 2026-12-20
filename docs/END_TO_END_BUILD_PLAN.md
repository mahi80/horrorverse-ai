# HORRORVERSE AI — End-to-End Ubuntu Build and Delivery Plan

**Repository:** https://github.com/mahi80/horrorverse-ai
**Target environment:** Ubuntu 24.04 on WSL 2, Python 3.12, NVIDIA GeForce RTX 4080 Laptop GPU (approximately 12 GB VRAM), 32 GB system RAM
**Product goal:** A local-first horror-story production studio that creates complete YouTube episodes and derives Instagram/Facebook short-form promotional edits.

This document is the implementation source of truth for the next build phases. Execute one phase at a time. After each phase, run its checks, update this plan with actual results, and commit the code and documentation to `main`. Do not claim a phase is complete until its acceptance checks pass on the user's Ubuntu machine or in CI.

---

## 1. Product scope and operating principles

### Intended workflow

1. Create a horror episode project from a premise, target duration, language, tone, and visual style.
2. Generate and edit a complete script with a coherent beginning, escalation, climax, and ending.
3. Break the script into scenes and shots with narration, visual prompts, timing, and sound cues.
4. Define reusable character/location/style references to preserve continuity across scenes.
5. Generate still images locally; optionally animate selected shots when the installed GPU model supports it.
6. Generate narration, dialogue, ambience, and effects using local tools where practical.
7. Assemble the episode using FFmpeg, with subtitles, transitions, music/effects, and credits.
8. Render a complete 16:9 YouTube master and derive 9:16 short promotional edits for Instagram/Facebook.
9. Review every output in a human approval stage.
10. Export files and metadata. Social publishing is a later optional integration using official APIs and explicit per-post approval.

### Non-negotiable principles

- Local-first; no paid API is required for the core workflow.
- Do not download huge model weights during the base installer.
- Keep model weights, generated media, secrets, and logs out of Git.
- Use PostgreSQL for project metadata and workflow state; store large media files on the local filesystem.
- Do not expose the development API to the public internet by default.
- No automatic social posting. Require user review and confirmation.
- Use pinned/compatible dependency ranges and record tested versions.
- Every phase must have tests, documentation, and a Git commit.
- Prefer small, replaceable provider adapters over coupling the application to one model.

---

## 2. Current machine and repository baseline

The initial Ubuntu diagnostic reported:

- Ubuntu 24.04.1 LTS on WSL.
- Python 3.12.3.
- NVIDIA GeForce RTX 4080 with approximately 12 GB VRAM visible through WSL.
- PostgreSQL 16.16 installed and accepting connections after the bootstrap.
- FFmpeg 6.1.1 installed.
- FastAPI, SQLAlchemy, Psycopg 3, and Alembic installed.
- Initial API test suite: 3 passed.

The base installer has since been extended to create a local PostgreSQL role/database and write a generated connection string to the ignored `.env` file. The database connection module and `/health/database` endpoint have been added. Verify these on the machine before building on them.

**Current limitations at this implementation stage:**

- PostgreSQL project, character, scene, asset and render-job persistence plus Alembic migrations are implemented; repeat the workstation acceptance checks on WSL before relying on the target machine.
- The local dashboard is an early workflow UI, not yet the full screenplay editor, location bible, timeline editor or complete gallery.
- Ollama story generation, ComfyUI still-image queue/import, Piper narration and FFmpeg master/teaser rendering are implemented as configurable local integrations; no model weights, Hindi voice or checkpoint have been selected and verified on the target GPU.
- The render API is still synchronous for local production; worker supervision, active process cancellation and stale-job recovery remain incomplete.
- YouTube, Facebook and Instagram OAuth, uploads, publishing-status tracking and analytics are not implemented. No social account is connected and no content is published.
- Image-to-video animation, dialogue voice casting, full ambience/effects generation and final audio mastering remain outstanding.

---

## 3. Phase 0 — Verify and stabilize the Ubuntu workstation

### Run from Ubuntu

```bash
cd ~/horrorverse-ai
git pull
chmod +x scripts/install-ubuntu.sh scripts/ubuntu-system-check.sh
./scripts/ubuntu-system-check.sh
```

If the environment is not installed or the installer needs to be rerun:

```bash
./scripts/install-ubuntu.sh
```

### Verify

```bash
pg_isready
psql --version
ffmpeg -version | head -n 1
python3 --version
nvidia-smi
source .venv/bin/activate
pytest
```

### Acceptance criteria

- PostgreSQL reports accepting connections.
- The local `.env` exists and is not tracked by Git.
- The database health endpoint can execute `SELECT 1`.
- FFmpeg runs.
- GPU is visible from WSL.
- Tests pass.

Do not put the contents of `.env` or credentials in a diagnostic report, issue, screenshot, or commit.

---

## 4. Phase 1 — Complete database foundation

### Implementation

1. Configure SQLAlchemy 2.x session management and a request-scoped database dependency.
2. Configure Alembic to read the application's database URL safely from environment settings.
3. Create the initial migration for:
   - `projects`: title, premise, status, target platforms, visual style, language, target duration, timestamps.
   - `characters`: project, name, description, visual reference metadata.
   - `scenes`: project, sequence number, narration, visual prompt, duration, sound notes, status.
   - `assets`: project/scene relation, asset type, local relative path, checksum, metadata.
   - `jobs`: job type, state, progress, error summary, start/end timestamps.
4. Add indexes and foreign keys; use cascading behavior deliberately.
5. Add repository/service layers; keep SQL out of API route functions.
6. Add CRUD endpoints for projects, characters, and scenes.
7. Add tests using a dedicated test database or isolated transaction strategy.
8. Add database backup and restore instructions.

### Acceptance criteria

- `alembic upgrade head` creates the schema from an empty database.
- A project can be created, read, updated, and deleted through the API.
- Scenes and characters remain after API restart.
- Tests do not modify the user's development database.
- Migration downgrade/upgrade behavior is documented and tested where safe.

---

## 5. Phase 2 — Local AI runtime and model selection

### First inspect the actual GPU runtime

```bash
nvidia-smi
source .venv/bin/activate
python -c "import sys; print(sys.version)"
```

Install PyTorch only after checking the current official PyTorch selector for a CUDA wheel compatible with the installed NVIDIA driver:

https://pytorch.org/get-started/locally/

Then verify:

```bash
python -c "import torch; print('Torch:', torch.__version__); print('CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU fallback')"
```

### Runtime strategy

- Use a local LLM runtime for script drafting and scene planning. Evaluate a small quantized instruction model first; compare output quality, RAM/VRAM use, latency, and license.
- Use a local image-generation pipeline with a model that fits the 12 GB VRAM budget using appropriate precision, resolution, and memory-saving settings.
- Start with still images. Use FFmpeg motion effects (pan, zoom, parallax where possible) for reliable episode production.
- Treat image-to-video as optional and experimental until a model is proven to fit the hardware.
- Cache models and generated intermediates outside the repository.
- Add a capability check and CPU/fallback behavior where feasible.

### Model governance

For every model, document its exact name, source, license, disk footprint, VRAM requirement, tested settings, and any restrictions on commercial use. Never assume a model is commercially usable just because its weights are downloadable.

### Acceptance criteria

- GPU inference smoke test succeeds.
- One short prompt produces a valid local output.
- Memory usage and generation time are recorded.
- No model weights or cache directories are committed.

---

## 6. Phase 3 — Story and screenplay engine

### Implementation

1. Define structured output schemas for episode outline, characters, scenes, shots, dialogue, narration, and sound cues.
2. Generate a premise expansion and beat sheet.
3. Generate a full script with a clear ending and target runtime.
4. Add consistency checks for character names, scene ordering, unresolved plot threads, and duration.
5. Allow manual editing and regeneration of selected sections.
6. Store prompt/model/version metadata for reproducibility.
7. Add a human approval state before storyboard generation.

### Acceptance criteria

- A sample premise generates a complete structured script.
- Script has a beginning, middle, climax, and ending.
- Scene numbering and references validate.
- User can edit and save the script.
- Script and edits persist in PostgreSQL.

---

## 7. Phase 4 — Storyboard, character continuity, and image generation

### Implementation

1. Create character bibles with stable descriptions and approved reference images.
2. Create location and visual-style bibles.
3. Generate a shot list from each scene.
4. Build an image-provider interface and at least one local implementation.
5. Add image dimensions, prompt, seed, model version, and generation parameters to asset metadata.
6. Add retry, cancellation, and failure handling.
7. Provide a gallery for selecting/rejecting/regenerating images.
8. Keep accepted images as immutable versioned assets.

### Acceptance criteria

- Generate a storyboard for a short sample episode.
- Reuse the same character reference across multiple scenes.
- Failed image jobs can be retried without losing completed assets.
- Generated image files are stored locally and their metadata is persisted.

---

## 8. Phase 5 — Voice, dialogue, and sound design

### Implementation

1. Define TTS and audio-provider interfaces.
2. Evaluate local TTS voices and licenses before selecting a default.
3. Support narration and per-character dialogue tracks.
4. Generate or import ambience and sound effects from legally usable sources.
5. Store audio assets with duration, sample rate, voice/model metadata, and scene relation.
6. Add volume normalization and mixing through FFmpeg.
7. Keep music/effects levels adjustable and avoid clipping.

### Acceptance criteria

- Produce a narration track for a sample scene.
- Produce a mixed scene audio track.
- Audio duration aligns with scene timing.
- User can replace a voice or sound asset without rebuilding unrelated scenes.

---

## 9. Phase 6 — Video assembly and export

### Implementation

1. Build an FFmpeg-based renderer from scene assets and timeline metadata.
2. Support 16:9 YouTube master output.
3. Support 9:16 short-form edits derived from approved shots.
4. Add subtitles, title cards, end cards, transitions, and audio mixing.
5. Add render presets for resolution, frame rate, codec, bitrate, and quality.
6. Validate output streams with FFprobe.
7. Track render jobs, progress, logs, and recoverable failures.
8. Keep source assets and final exports separate.

### Acceptance criteria

- Render a short end-to-end episode without manual FFmpeg command editing.
- Render a vertical teaser from the same project.
- Output files play correctly and pass FFprobe validation.
- Re-rendering one scene does not require regenerating all scenes.

---

## 10. Phase 7 — Studio user interface and workflow

Build a local web interface with these areas:

1. Projects dashboard.
2. New project wizard.
3. Script editor.
4. Character and location bible.
5. Storyboard and image gallery.
6. Voice/audio review.
7. Timeline and render settings.
8. Render queue and logs.
9. Export/download area.
10. Settings for model paths, GPU capability, and storage.

Keep API and UI separated. The UI should show clear job states, errors, progress, and explicit review/approval actions.

### Acceptance criteria

A user can complete the workflow from project creation to exported episode without using the command line for normal production tasks.

---

## 11. Phase 8 — Platform-specific packaging and publishing

### First release: export-only

Generate:
- YouTube full episode, thumbnail, title, description, and captions.
- Instagram Reel teaser(s), captions, and CTA to the full YouTube episode.
- Facebook Reel and optional full-episode export.

### Later optional integrations

Use official platform APIs only. Implement account connection, permission checks, token storage outside Git, upload status, retry behavior, and explicit user approval for every publish. Do not automate browser login or bypass platform restrictions.

### Acceptance criteria

- All platform exports are derived from the same approved episode.
- Aspect ratios and durations are validated.
- Publishing cannot occur without explicit confirmation.
- No credentials or tokens are stored in source control.

---

## 12. Phase 9 — Security, reliability, and release readiness

Implement and test:

- Authentication for any non-loopback deployment.
- Local-only binding by default.
- File path validation and upload size/type limits.
- No arbitrary shell command execution from user input.
- Secret redaction in logs and API errors.
- Safe handling of untrusted model output and uploaded media.
- Job cancellation and cleanup.
- Database backup/restore.
- Disk-space checks and model cache controls.
- Dependency/license inventory.
- Error recovery and partial pipeline failures.
- CI for lint, unit tests, and migration checks.

### Acceptance criteria

- Tests cover unauthorized access where authentication is enabled.
- Invalid file paths and oversized uploads are rejected.
- Provider failures do not corrupt project state.
- Secrets are absent from logs and Git history.
- CI is green on the release branch.

---

## 13. Standard developer commands

### Pull latest changes

```bash
cd ~/horrorverse-ai && git pull
```

### Install/update system and Python dependencies

```bash
cd ~/horrorverse-ai && git pull && chmod +x scripts/install-ubuntu.sh && ./scripts/install-ubuntu.sh
```

### Activate environment and run API

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
uvicorn horrorverse.api:app --reload
```

### Run checks

```bash
cd ~/horrorverse-ai
source .venv/bin/activate
pytest
ruff check .
```

### Review and commit code changes

```bash
git status
git diff
git add <specific-files>
git commit -m "Describe the change"
git push
```

Do not blindly use `git add .` when logs, generated media, secrets, or local experiments may be present.

---

## 14. Required Git workflow for every implementation phase

For each phase:

1. Inspect the existing repository and avoid replacing working code blindly.
2. Create a small, coherent implementation with tests.
3. Update this plan's status and add a short changelog entry below.
4. Run formatting, lint, unit tests, and any relevant integration checks.
5. Record which checks actually ran and their results.
6. Commit code, tests, and documentation to GitHub.
7. Provide the user with the exact one-line `git pull` and any install/run command required.
8. Never report success for checks that were not executed.

### Status legend

- `NOT STARTED`: no implementation yet.
- `IN PROGRESS`: implementation underway.
- `IMPLEMENTED`: code exists but acceptance checks may remain.
- `VERIFIED`: acceptance checks passed in the target environment.

### Phase status

| Phase | Scope | Initial status |
|---|---|---|
| 0 | Ubuntu workstation verification | VERIFIED — checks re-run on kavyansh Ubuntu WSL 2026-12-20; see changelog |
| 1 | PostgreSQL schema, migrations, persistent CRUD | VERIFIED — repository layer, migration test and live PostgreSQL CRUD/restart checks passed on kavyansh 2026-12-20; see changelog |
| 2 | Local AI runtime and model validation | VERIFIED — live Ollama Hindi story generation, ComfyUI GPU image generation/import, Piper Hindi narration, and post-WSL-reboot persistence for Ollama/ComfyUI/API verified on kavyansh 2026-12-20; model license and narration-density caveats recorded below. Image-to-video hardware/model feasibility report added 2026-12-20 (`docs/IMAGE_TO_VIDEO_FEASIBILITY_REPORT.md`); no video model is approved or downloaded and animation is not yet verified |
| 3 | Story and screenplay engine | IN PROGRESS — structured stories now include realism bibles and validated suspense questions/clue/payoff maps; editorial UI, persisted story versions and local-model quality evaluation remain |
| 4 | Storyboard and image generation | IN PROGRESS — live ComfyUI GPU still generation/import and reboot autostart verified on kavyansh; only one scene image is proven, while remaining-scene generation, continuity/gallery review and complete episode storyboard acceptance remain. Image-to-video feasibility report is documentation only; no animation model approved/downloaded |
| 5 | Voice and sound | IN PROGRESS — real Hindi Piper narration rendered, persisted and verified across WSL reboot; short narration density leaves aligned silence, human listening review, dialogue, ambience/effects and final sound design remain |
| 6 | FFmpeg video assembly | VERIFIED — project 9 16:9 master and 9:16 English-captioned social teaser both rendered on kavyansh and passed full decode/FFprobe checks; video and subtitle exports served correctly, with extracted caption frames visually reviewed. See 2026-12-20 WSL verification changelog. Production worker/cancellation and additional quality work remain separate reliability backlog items |
| 7 | Studio UI | NOT STARTED |
| 8 | Platform exports and optional publishing | IN PROGRESS — project 9 master/vertical teaser exports and English caption file verified on kavyansh; OAuth, official platform upload integrations and publishing remain deferred pending product-owner approval |
| 9 | Security and release readiness | NOT STARTED |

---

## Owner-priority WSL environment baseline and execution handoff — 2026-12-20 20:56

**Treat this as the current verification-bot baseline. Do not spend time rediscovering the already-verified environment.** Source: read-only audit from the verification bot on MAHI/kavyansh, 2026-12-20 20:56. Baseline main: `ae8162e`; at that SHA, `ruff check .` was clean and `pytest` reported 118 passed, 1 pre-existing Starlette/httpx deprecation warning. This is a historical baseline; always fetch/rebase onto the current upstream before editing and run the checks again.

### Environment already verified on kavyansh

- Ubuntu 24.04.1 LTS, Python 3.12.3, project `.venv`.
- NVIDIA RTX 4080 Laptop GPU, 12282 MiB VRAM, driver 617.42.
- FFmpeg and FFprobe 6.1.1.
- PostgreSQL 16 is active and accepting connections.
- API is running on `127.0.0.1:8000`, returns HTTP 200; `/api/v1/capabilities` reports all pipelines adapter-ready.

### Known blockers — do not re-probe from scratch

1. **Ollama:** binary exists at `/usr/local/bin/ollama`; approximately 20 GB of model data is cached under `~/.ollama/models`. Service is inactive and port 11434 is unreachable. First inspect cached models with `ollama list`; then start the existing service (or `ollama serve`) and verify `/api/tags`/health. Do not pull models unless the cache is insufficient and the owner approves.
2. **ComfyUI:** no checkout was found under `/home/mahi` or `/opt`; port 8188 is closed. Installation/configuration is required. Wire the local workflow and checkpoint paths into local configuration. Do not download a checkpoint without owner approval.
3. **Piper:** not on PATH, no `piper-tts` in `.venv`, and no voice model files were found. Installation plus a Hindi-capable voice model and local `PIPER_MODEL_PATH` are required. Confirm voice/model licensing before use.
4. **Local configuration:** `.env` currently sets only `DATABASE_URL`; `OLLAMA_*`, `COMFYUI_*`, `PIPER_*`, `OUTPUT_DIR` and related optional settings are not configured. Configure locally; never commit `.env` or secrets.

### Strict product-owner priority — do not jump ahead

1. Make the existing application reliably run on WSL using the already-verified Python/.venv, PostgreSQL and FFmpeg; start and verify Ollama first.
2. Complete story → screenplay → characters → storyboard workflow.
3. Prove real local Hindi image and voice inference (not mocks).
4. Produce one complete rendered horror episode.
5. Produce the vertical social teaser.
6. Only after the core production pipeline is proven, implement publishing integrations.

Do not spend time on YouTube/Meta publishing or OAuth while the core episode workflow remains unverified.

### Immediate Ollama recovery — execute before ComfyUI/Piper work

The environment audit already established that the Ollama binary and model cache exist; only the service/runtime is unavailable. On kavyansh, run these checks in order and record sanitized output:

```bash
cd ~/horrorverse-ai
command -v ollama
ollama --version
ollama list
systemctl is-active ollama || true
sudo systemctl start ollama
systemctl is-active ollama
curl --fail --silent --show-error http://127.0.0.1:11434/api/tags
```

If the systemd service is not installed or cannot be started, do not install or pull anything automatically. Check `ollama serve --help`; run `ollama serve` in a dedicated terminal as the local user and repeat the API check. Do not launch duplicate background daemons. Use only a model name returned by `ollama list`; set local `OLLAMA_BASE_URL=http://127.0.0.1:11434` and `OLLAMA_MODEL=<existing-cached-model>` in the ignored `.env` (never commit or print the file). Verify the configured model with a small direct generation request, then run the application's actual Hindi story-generation endpoint and verify the persisted story-package can be reloaded. A successful `/api/tags` response alone is runtime connectivity, not proof of story generation.

If cached models are absent or unsuitable, stop before pulling a replacement and report the exact model capability/size requirement for owner approval.

### Required execution for this handoff

- Start with `git fetch origin && git pull --rebase origin main`; check the current SHA and preserve upstream changes. Before every push, repeat fetch/rebase, `ruff check .`, and `pytest`. If upstream advances, rebase and rerun checks; never force-push or overwrite upstream files.
- Fix/start what can be fixed safely, beginning with Ollama. For ComfyUI and Piper, document exact install/configuration commands and proceed only where a suitable local checkpoint/voice and licensing are available. Do not download large models or weights without approval.
- Keep API bound to `127.0.0.1`.
- Do not commit `.env`, credentials, logs, DB dumps, model weights, generated media or other local runtime artifacts.
- Review media integration tests before changing them. Preserve the FFmpegRenderer soundtrack input-ordering fix and the `stream_disposition=default` ffprobe assertion in `tests/test_media_playback.py`. Do not revert the test-compatibility fixes `d06c7d0` (both story-approval phrasings) or `ae8162e` (import sort).
- Update the phase status table and changelog in this document for every increment. Phase 0 and Phase 1 are VERIFIED per the kavyansh acceptance evidence; Phases 2–9 remain NOT STARTED/IN PROGRESS as applicable. CI/unit tests alone never justify VERIFIED.
- The verification bot on MAHI/kavyansh will rerun the same probes to confirm claims. Coordinate by pushing small, testable increments and reporting exact commit SHAs.

### Milestone completion report — mandatory evidence

For each milestone, include:
1. Actual exported video path on WSL, if a render milestone has been completed.
2. Actual `ruff check .` and full `pytest` output/count.
3. FFprobe and playback evidence for rendered media.
4. Exact Git commit SHA pushed to `main`.
5. Explicit list of anything not executed, not verified, or blocked and why.

Do not claim success for a component based on an adapter-ready capability flag, mocked tests, installation presence, or documentation alone. Demonstrate actual inference/rendering on kavyansh.

---

## Immediate WSL validation handoff — 2026-12-20

**Action requested from the WSL/parallel coding agent:** Pull and validate the latest `main` before further feature work. This handoff covers immutable story-revision and approval-gate hardening.

Code commits to validate: `11e1a00d5851fc0d52ff01b13ca5311d3e59b6c3` and `c40d9f1f64862ed47f54d8dda53e499b273d2acf`. Pull the latest `main` and confirm the latter commit is an ancestor of `HEAD` before testing. This includes the relative-output-directory persistence fix and its API regression test.

Run on the target Ubuntu 24.04 WSL machine:

```bash
cd ~/horrorverse-ai
git fetch origin
git checkout main
git pull --ff-only origin main
git rev-parse HEAD
source .venv/bin/activate
ruff check .
pytest -v
```

Inspect the latest changes in:
- `src/horrorverse/asset_pipeline.py`: `ensure_story_approved` must gate production on the newest story-package asset only; an older approved revision must not authorize a newer pending/rejected revision.
- `src/horrorverse/api.py`: each generated story package must use a unique immutable filename; a failed database commit must remove only the newly written revision and leave prior revisions intact.
- `tests/test_asset_pipeline.py`: regression test must prove older-approved/newer-pending is blocked and becomes allowed only after the newer revision is approved.

Also run the targeted test:
```bash
pytest -q tests/test_asset_pipeline.py
```

Report the exact checked-out SHA, Ruff result, full pytest count, targeted test result, and any failure with sanitized logs. Do not include `.env`, credentials, access tokens, model weights, or generated media. If the checked-out SHA differs from the expected SHA, report it before changing files. Do not mark any phase VERIFIED based on CI alone; update phase status only after relevant workstation acceptance checks pass.


**CI feedback before WSL handoff:** GitHub Actions run #324 on `ab8f81c` passed Ruff but found one regression-test assertion mismatch (116 passed, 1 failed). The production gate behaved as intended; its error message was clarified to preserve the existing public error phrase while also identifying the latest revision. The WSL agent must validate the updated SHA above, not the earlier commit.

**Follow-up fix:** Story package generation now resolves `settings.output_dir` to an absolute root before composing the project path and deriving the managed relative path. This avoids `Path.relative_to()` failure when the configured output directory is the default relative value (`outputs`). Added an API regression test that generates and reloads a story using a relative output directory.
## 15. Changelog
## Kavyansh live ComfyUI image-generation verification — 2026-12-20

**Verified on kavyansh at repository HEAD `90a430e`:**

- ComfyUI v0.49.0 installed at `/home/mahi/ComfyUI`; user unit `comfyui.service` is enabled and active, bound to `127.0.0.1:8188`. `/system_stats` returned HTTP 200.
- PyTorch `2.16.0+cu132` reported CUDA enabled on the NVIDIA RTX 4080 Laptop GPU.
- Checkpoint: `models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors` (2.0 GB), downloaded from Comfy-Org's stable-diffusion-v1-5-archive.
- Workflow: `/home/mahi/horror/horrorverse-workflows/fear_still_api.json`, configured through `COMFYUI_WORKFLOW_PATH` in `horrorverse-api.service`. Workflow uses 768×512 output, 25 steps, DPM++ 2M Karras and HORRORVERSE placeholders.
- Local runtime diagnostics reported Ollama ready; ComfyUI ready with workflow configured and file present; Piper not configured; FFmpeg/FFprobe available; API bound to `127.0.0.1`.
- Live project 9 proof for approved story `छिद्र`: `POST /api/v1/projects/9/scenes/2/generate-visual` returned prompt ID `5844d4ec-8eeb-437c-898a-b67caa4c0f01`; ComfyUI execution completed in 7.27 seconds. Import returned asset ID 2 at `projects/9/assets/scene-001-fear-v001-b7a0f207.png`.
- Imported image is a 768×512 RGB PNG (656 KB), SHA-256 `6049c70c5dfb3a487699c737cab80741c7b1c4cba85671c3e31bd70f8298f159`, with `review_status=pending`. The media endpoint returned HTTP 200 and the image was visually inspected as a coherent monochrome horror still, not a blank output.
- This is live local GPU inference and import evidence, not a mocked test. It proves one scene image only; it does not prove reboot autostart or full-episode storyboard continuity.

**Remaining blockers:** Piper executable and Hindi-capable voice model are not installed/configured, so Hindi narration inference is still unverified. ComfyUI reboot autostart has not yet been tested. Phase 2 and Phase 4 therefore remain **IN PROGRESS**, not VERIFIED. No Piper/voice generation is claimed.

## Kavyansh live Ollama verification — 2026-12-20 21:19

**Verified on kavyansh at commit `95c0ab7` (`95c0ab7c9cc7865699342a1860186e28e6ae91b8`):**

- `ruff check .`: All checks passed.
- `pytest`: 120 passed, 1 warning.
- Ollama was not systemd-managed (`systemctl is-active ollama` returned `inactive`). It was started successfully as a user process with `nohup /usr/local/bin/ollama serve`; local API `:11434` returned HTTP 200.
- Cached models reported by `ollama list`: `nomic-embed-text:latest`, `qwen2.5:7b`, `qwen2.5:14b`, `mistral:latest`. No model downloads were performed.
- API restarted on `127.0.0.1:8000`; `/health` returned 200. `OLLAMA_MODEL=qwen2.5:14b` was supplied only in the process environment, not committed to `.env`.
- `/api/v1/diagnostics/local-runtime`: Ollama `ready`, configured model available; ComfyUI `offline` and workflow not configured; Piper `not_configured`; FFmpeg and FFprobe available; API bind host remained `127.0.0.1`.
- Fixed Ollama structured generation: use Ollama `format: "json"`, include the Pydantic schema and required-key guidance in the prompt, and retry up to three times for JSON/Pydantic validation failures with bounded validation feedback. This avoids Ollama's grammar parser failure on the full Pydantic schema passed as `format`.
- Live Hindi generation: `POST /api/v1/projects/9/generate-story` with language `hi` and target duration 3 minutes returned HTTP 200 in 117.7 seconds using `qwen2.5:14b`. Generated package title: `छिद्र`; 1 character, 4 scenes, 210 seconds total, and Devanagari narration in every scene.
- Persistence: story-package, scenes and characters endpoints returned 200 before and after API restart. Reloaded JSON was byte-for-byte equivalent to the generated package; review status remained pending. Stored package: `outputs/projects/9/story/story-package-b09d26a182514d37bcddfd6fa119de68.json`.

**Remaining Phase 2 blockers:** ComfyUI is not installed/configured (port 8188 offline); Piper executable and Hindi voice model are absent; Ollama currently runs as a user-launched process and has no reboot-persistent service/start mechanism. The process-level `OLLAMA_MODEL` override must remain separate from the committed environment: putting it in `.env` currently conflicts with a persistence test expecting the default `llama3.1:8b`. No image or voice inference has been verified. Therefore Phase 2 remains **IN PROGRESS**, not VERIFIED. This live report verifies Ollama story generation and persistence only; it does not verify the complete local AI runtime.

- 2026-12-20: Added `GET /api/v1/diagnostics/local-runtime`, a read-only readiness endpoint for Ollama (reachable/cached model tags), ComfyUI (health/workflow file), Piper (executable/voice files), and FFmpeg/FFprobe. It does not download models, invoke inference, write files, or expose configured filesystem paths. Added API tests for ready and missing/offline states and documented the endpoint. Phase 2 is IN PROGRESS only; real Ollama startup and Hindi generation still require kavyansh verification. No WSL execution is claimed for this increment.
- 2026-12-20: Added the verification bot's read-only kavyansh environment baseline and strict owner-priority sequence. Clarified that Phase 8 publishing work is deferred until the core episode/teaser pipeline is verified. Added a no-download Ollama recovery runbook: inspect cached models, start the existing service, verify the local API, then prove actual Hindi story generation and persistence.

- 2026-12-20: Initial end-to-end delivery plan created from the current repository and Ubuntu diagnostic baseline.
- 2026-12-20: Phase 1 foundation added: SQLAlchemy records for projects, characters, scenes, assets and jobs; Alembic initial migration; request-scoped sessions; persistent project/character/scene CRUD APIs; isolated SQLite persistence tests.
- 2026-12-20: Phase 1 verified on kavyansh (Ubuntu 24.04 WSL). Changes: fixed missing `JobRecord.project` relationship that broke all mapper configuration; extracted `src/horrorverse/repository.py` so SQL stays out of API route functions (`api.py` now uses `Annotated[Session, Depends(get_db)]`); narrowed `/health/database` exception handling to `SQLAlchemyError`; added `tests/test_migrations.py` running `alembic upgrade head` / `downgrade base` / `upgrade head` against a temporary SQLite file (development PostgreSQL untouched) plus a migrated-schema vs model-column parity check; documented schema downgrade/upgrade in `docs/DATABASE_OPERATIONS.md`; fixed all ruff findings across the repo. Checks actually run on kavyansh: `pytest` → 8 passed, 1 warning (Starlette TestClient deprecation); `ruff check .` → All checks passed; `alembic downgrade base` then `alembic upgrade head` on the dev PostgreSQL → tables after downgrade `['alembic_version']`, after upgrade `['alembic_version', 'assets', 'characters', 'jobs', 'projects', 'scenes']`, `alembic current` → `0001_initial (head)`; live API on `127.0.0.1:8000` → POST project/character/scene 201, API process restarted, GET project/characters/scenes still returned the records, PATCH 200, DELETE 204, GET 404, project list empty after cleanup; Phase 0 re-check → `pg_isready` accepting connections, psql 16.16, ffmpeg 6.1.1, Python 3.12.3, `nvidia-smi` reports RTX 4080 Laptop GPU 12282 MiB, `.env` matched by `.gitignore`, `/health` and `/health/database` 200 ok. Phases 2–9 remain NOT STARTED.
- 2026-12-20: Pulled parallel-bot foundations `ee6dc86`/`34b35d9`/`5537764` (FFmpeg renderer, Phase 6 partial) and `12d065d`/`d3ce091`/`9a0fb71` (Ollama story provider adapter, Phase 2/3 partial). Fixed 3 ruff violations in `tests/test_ffmpeg.py` and `tests/test_ollama.py` (unused import, SIM117 nested `with`). Checks run on kavyansh: `ruff check .` → All checks passed; `pytest` → 16 passed, 1 warning. Plan statuses for Phases 2 and 6 unchanged (NOT STARTED) until their acceptance checks run on kavyansh.
- 2026-12-20: Pulled parallel-bot commits `3bdd388`–`f74b31c` (ComfyUI client), `b593004`–`ee103b1` (bilingual subtitles/audio), `c4bf22a`/`be63b2b` (real FFmpeg playback integration tests). Fixed `FFmpegRenderer` soundtrack ordering: ffmpeg rejected `-map` placed before the soundtrack `-i` input; soundtrack input is now appended with the other inputs. Fixed the new integration test's ffprobe query to request `stream_disposition=default` so the default-audio assertion can see it. Checks run on kavyansh: `ruff check .` → All checks passed; `pytest` → 27 passed, 1 warning (including the 2 real FFmpeg/FFprobe playback and bilingual mux integration tests).
- 2026-12-20: Handoff note for the parallel bot from kavyansh verification: `main` was verified at `1d17b3e` (ruff clean, 27 passed). Always `git pull --rebase origin main` before pushing; CI runs `ruff check .` and `pytest` on Python 3.11. Phase 0 and Phase 1 are VERIFIED; Phases 2-9 remain NOT STARTED. Keep executing this plan sequentially, update the status table and changelog with checks actually run on kavyansh, never mark a phase VERIFIED until its acceptance checks pass there, and do not revert the `FFmpegRenderer` soundtrack input-ordering fix or the `stream_disposition=default` probe in `tests/test_media_playback.py`.

- 2026-12-20: Phase 6 media pipeline expanded on main: added 9:16 vertical teaser rendering with contain/cover framing, a real portrait playback integration test, and an FFmpeg subtitle burn-in helper with Devanagari font configuration and error handling. Added unit tests and `docs/SUBTITLE_RENDERING.md`. Phase 6 is IMPLEMENTED, not VERIFIED; target Ubuntu/WSL tests and visual playback review are still required. Existing soundtrack input ordering and ffprobe default-audio checks must be preserved.

- 2026-12-20: Added a reusable scene-audio mixer (`horrorverse.audio.mix_scene_audio`) supporting scene-relative clip timing, per-clip gain, optional looping background music, a final limiter, and AAC output; added validation/error tests and `docs/AUDIO_MIXING.md`. Extended `FFmpegRenderer.render` with opt-in video crossfades (`transition_seconds`; hard cuts remain the default), validation, tests, and `docs/SCENE_TRANSITIONS.md`. These are implementation increments only: no claim of WSL execution or visual/audio acceptance is made. Preserve the existing soundtrack input-ordering fix and `stream_disposition=default` FFprobe integration assertion. Next: run lint/unit/integration tests on kavyansh, then exercise real Hindi/English audio, subtitle burn-in and scene audio mix; inspect lip/audio sync and transition boundaries before Phase 6 can be VERIFIED.

- 2026-12-20: Added persistent render-job lifecycle tracking using the existing `jobs` table: create/list/read/update API endpoints, project scoping, validated state transitions (`queued` → `running` → terminal), progress bounds, start/finish timestamps, bounded failure summaries, and persistence/API tests. Added `docs/RENDER_JOB_TRACKING.md`. This is tracking metadata only: a background worker, real FFmpeg execution integration, live progress reporting, cancellation of active processes, and stale-job recovery are still outstanding. No WSL test results are claimed by this commit.

- 2026-12-20: Added `RenderJobWorker`, a single-iteration persistent queue worker that claims queued jobs using row locking/skip-locked semantics, invokes registered job-type handlers, persists monotonic progress, and records completed/failed states with bounded error summaries. Added SQLite worker tests for progress, completion, empty queue, unregistered handlers, and handler failure; documented the worker boundary in `docs/RENDER_WORKER.md`. This is a worker primitive, not yet a production render service: project asset resolution, real FFmpeg handler registration, process polling/supervision, cancellation of active FFmpeg processes, stale-job recovery, and PostgreSQL multi-worker concurrency validation remain outstanding. Do not mark Phase 6 VERIFIED.

- 2026-12-20: Added real FFmpeg integration coverage for crossfade output duration/playability and scene-audio mixing with delayed dialogue plus background music. The first GitHub Actions run associated with render-job API commit `35f200f` failed at `ruff check .` because the new RenderJob schema imports were out of order in `api.py` and `repository.py`; both import blocks were corrected in subsequent commits. That run skipped pytest, so it is not a passing validation. Later worker/audio/transition changes have not yet been confirmed by a completed CI run or by kavyansh WSL. Re-run `ruff check .` and the complete `pytest -v` suite on the latest main before relying on these changes.

- 2026-12-20: Started Phase 3 structured story-engine work without downloading models: added Pydantic contracts for episode packages, character bibles and scene beats; validation enforces sequential scene numbering and rejects undeclared character references. Extended the Ollama adapter with schema-constrained JSON generation and Hindi-first defaults (English selectable), plus unit tests and `docs/STRUCTURED_STORY_ENGINE.md`. The earlier CI run at `35f200f` failed only at Ruff import ordering in the render-job additions; the two import blocks were corrected afterward. The worker, audio/crossfade integration tests and structured story-engine commits are newer than that run and have not yet received a confirmed green CI result. Target-model generation and quality remain unverified until a model is installed and tested on WSL.

- 2026-12-20: GitHub Actions run `50635930881` reached Ruff and reported two new findings in the structured story work: a missing-response exception type and a quoted forward return annotation. Both were corrected in commits `62e9fb5` and `e9c23f9`. The run skipped pytest after lint failed; the next CI run must validate the fixes and all accumulated tests. Also added Ollama `/api/tags` model discovery and configured-model availability checks with tests and documentation; no model was installed or downloaded.

- 2026-12-20: Added HORRORVERSE AI Fear Engine with Pydantic `FearBeat`/`FearProfile` schemas and five intensity presets, defaulting story packages to preset 5 (`extreme_cinematic`). Ollama's structured-story prompt now requests varied, scene-timed suspense, false scares, sudden reveals, psychological dread and emotional reveals. Added scene/timeline validation, preset beat-density and intensity caps, mandatory human-review flags, and tests. FFmpeg accepts approved scene-relative beats and ducks the background soundtrack to 8% during the silence-before/reveal/aftermath window; it does not synthesize loud impacts or strobe effects. Added mobile playback safety/preferences APIs for sound, sudden-reveal opt-out, reduced motion, photosensitivity-safe mode, optional haptics and a hard reported audio ceiling of 0.85; flash/strobe are always disabled. Added `docs/FEAR_ENGINE.md`, API/schema/renderer/unit tests and a real FFmpeg playback integration test. This is implemented code, not a claim of completed mobile UI, device haptics, model quality, measured true-peak loudness, or target-WSL verification. Every beat still requires human review; actual approval-state persistence is future work. Run `ruff check .` and the full `pytest -v` suite on the latest main and inspect the generated audio/video before marking any phase VERIFIED.

- 2026-12-20: Extended the Fear Engine into ComfyUI still-image generation. Added `FearVisualGenerator` to combine the FearBeat visual event, scene prompt, constrained shot cue and selected character-bible traits into a continuity-aware image prompt. Added safe API-workflow placeholder substitution for positive prompt, negative prompt and sampler seed; the adapter requires an explicit positive-prompt placeholder and submits the prepared graph through ComfyUI's local prompt API. Added normalized history/image-reference extraction and tests for prompt composition, continuity traits, token replacement, queue submission and result parsing. Updated `docs/COMFYUI_VIDEO_BACKENDS.md` and `docs/FEAR_ENGINE.md`. Phase 4 is IN PROGRESS, not verified: this adapter generates stills only; no local checkpoint/workflow was selected or run, no image bytes are ingested into the managed asset store, and no reviewer approval is persisted. Motion/video animation, GPU compatibility and actual visual quality require separate acceptance testing on the target workstation.

- 2026-12-20: Completed the next asset-to-render milestone. Added safe ComfyUI output import into `OUTPUT_DIR/projects/{project_id}/assets`, with project/scene scoping, raster extension checks, 50 MB cap, path traversal protection, SHA-256 checksums and immutable per-scene versions. New assets start as pending review; reviewer decisions are persisted in the existing `assets.metadata_json` without a database migration. Added project-scoped asset listing and review endpoints, plus an approved timeline builder that selects the newest approved version per scene and fails closed for missing approvals, missing files or checksum drift. Connected that timeline to `FFmpegRenderer` through `POST /api/v1/projects/{project_id}/render-approved`; added API and service tests and documented the workflow. Phase 4 and Phase 6 remain IN PROGRESS: tests/CI and actual WSL/ComfyUI/FFmpeg acceptance have not been executed in this session. The render endpoint is synchronous for local development; production-length renders should move to the existing worker queue before production deployment.


### Narrative realism and social campaign increment — 2026-12-20

- Added `RealismProfile` and `SuspenseBeat` contracts. Story packages can now carry specific setting details, everyday behaviours, believable human motives, supernatural rules, evidence/ambiguity, viewer questions, planted clues, escalation and a later payoff scene. Package validation rejects suspense references to nonexistent scenes and payoffs that occur before their setup.
- Strengthened Ollama's structured-story prompt: grounded, locally plausible settings and dialogue; rational character decisions under uncertainty; fair clues and delayed answers; earned climax; no stereotypes, fabricated claims of true events, coincidence-only resolutions, repetitive exposition or random jump-scare substitution. Fiction remains explicitly fiction unless the user supplies verifiable source material.
- Added a shared social campaign generator for YouTube Shorts, Facebook Reels and Instagram Reels. It creates a 30-second five-shot teaser plan, platform captions, hook/end-card text, hashtags, thumbnail copy and a common canonical YouTube episode destination. Facebook and Shorts carry the direct episode URL; Instagram directs viewers to the profile bio link because caption URLs are not a dependable clickable destination.
- Added `POST /api/v1/social-campaign/preview` and a publishing coordinator contract that refuses to publish without explicit per-post approval and a configured platform adapter. No OAuth tokens are stored and no content is uploaded by this increment.
- Publishing remains dependent on account setup and official API permissions. YouTube upload requires Google OAuth and the YouTube Data API; Instagram publishing requires an eligible professional account and Meta permissions, and hosted media accessible to Meta; Facebook publishing requires a Page token and publishing permissions. Do not claim a social account is connected until OAuth and a real upload test succeed.
- Checks: implementation and test files committed; no CI run or local WSL test was available during this increment. Phase 3 and Phase 8 remain IN PROGRESS, not VERIFIED.


- 2026-12-20: Added spoiler-aware vertical teaser rendering. The new teaser timeline selects the newest approved still for each eligible scene, verifies its checksum, excludes suspense payoff scenes (or protects the final scene when no suspense map exists), and caps the edit at 15–60 seconds. Added `POST /api/v1/projects/{project_id}/render-social-teaser`, returning the local 1080×1920 MP4 path and FFprobe metadata. Added tests for payoff exclusion, duration caps, approval gating and checksum drift. This is a real FFmpeg visual assembly, not yet a complete social creative: shot-specific on-screen text, voiceover, music, captions burned into video, platform-specific variants, OAuth and publishing remain outstanding. CI must pass and the target WSL machine must render/play the output before this milestone is considered verified.


- 2026-12-20: Added timed Hindi SRT captions to social teaser rendering. Caption cues are generated only for the same approved pre-payoff scene timeline and burned into the 9:16 MP4 by FFmpeg; the UTF-8 SRT is also retained beside the export. Added a real FFmpeg/FFprobe playback integration test for a captioned portrait MP4 and a spoiler-exclusion/timing unit test. This does not generate TTS audio, music, a dedicated campaign end card or per-platform variants. CI and WSL output playback are still required before marking this step verified.


- 2026-12-20: Started Phase 5 with a local Piper TTS adapter. It accepts an explicitly configured local ONNX voice and its matching JSON config, writes WAV narration through a no-shell subprocess call, bounds text input, validates RIFF output and never downloads models. Added mocked tests for missing assets, invalid input, command invocation and process errors. No voice model has been selected or installed, and no Hindi pronunciation/voice quality, CUDA inference, timing or commercial license has been verified. Phase 5 remains IN PROGRESS.


- 2026-12-20: Exposed the local Piper adapter through `POST /api/v1/voice/preview`. The endpoint requires explicit local `PIPER_MODEL_PATH` configuration and returns a local WAV path; it fails closed with 503 when no voice is configured. Added `.env.example` keys and API tests for unconfigured/configured states. This is a one-segment preview only: it does not yet persist scene narration assets, provide voice selection UI, batch-synthesize dialogue, or mix narration into episode/teaser timelines.


- 2026-12-20: Added scene-by-scene narration assembly in Phase 5. `render_story_narration` synthesizes each structured scene narration to its own WAV, probes actual duration, places it at the scene's timeline offset, rejects speech that exceeds the allocated scene duration (rather than cutting it), and mixes a full-length narration track with the existing FFmpeg audio mixer. Exposed through `POST /api/v1/voice/render-story`; added service and API tests. This remains unverified with a real Piper voice because no local voice/model is configured. Character dialogue casting, scene-specific voice profiles, soundtrack/effects selection and final episode mux are outstanding.


- 2026-12-20: Connected narration to project production. Added immutable, checksum-verified `narration_track` assets with pending/approved review state. `POST /api/v1/projects/{project_id}/voice/render-narration` synthesizes a story's scene narration, imports the mixed track into managed project storage, and leaves it pending review. The existing asset review endpoint can approve it; `POST /api/v1/projects/{project_id}/render-approved` now includes the latest approved narration track in the episode MP4 and fails closed if a narration asset exists but none is approved or its checksum has changed. FFmpeg mixes narration separately from background music so Fear Engine ducking applies only to music. Added asset lifecycle and real FFmpeg mix tests. Actual Piper voice rendering and WSL acceptance remain blocked until a local licensed voice is configured.


- 2026-12-20: Added project/story consistency checks before narration and teaser generation. The supplied structured script must match the project's saved scene sequence and exact scene durations; mismatched story packages are rejected rather than attaching narration/captions to unrelated project assets. Updated tests and workflow documentation. CI is running for this increment; WSL/Piper model acceptance remains pending.


- 2026-12-20: Added a final three-second Hindi YouTube CTA caption to the vertical teaser and tests to ensure it does not overlap narration captions or reveal suspense payoffs. The same teaser master can be reused on Shorts, Facebook Reels and Instagram Reels; platform-specific post copy continues to direct Instagram viewers to the bio link and Facebook/Shorts viewers to the canonical YouTube episode.


- 2026-12-20: Extended the vertical teaser renderer to include the project's latest approved narration track when one exists. The same FFmpeg pass now burns Hindi captions and mixes narration into the social teaser; if a narration asset exists but is pending or checksum-modified, the teaser render fails closed. Added real FFmpeg playback coverage for a captioned portrait MP4 with audio and an approval-gate test. CI must validate this increment; actual Piper voice quality and target WSL playback remain pending.


- 2026-12-20: Started Phase 7 with a local, dependency-free studio dashboard served at the FastAPI root URL. It supports project creation/selection, local Ollama Hindi story generation, scene management, asset review, narration generation, master/teaser rendering and campaign-copy preview. Added local story generation persistence: story package JSON, characters and scenes are saved; generated story packages begin pending review, and image import/final rendering now require story approval when a story package exists. Added environment configuration, package-data inclusion, tests and docs/LOCAL_STUDIO.md. This is an early workflow dashboard, not yet the full screenplay/storyboard/gallery/audio editor. CI and WSL browser acceptance remain pending.


- 2026-12-20: Added a checksum-verified GET endpoint for retrieving the project's persisted StoryPackage and updated the dashboard to restore it when a project is reopened. This keeps the generated script available after browser refresh and fails closed if the JSON file is missing, corrupted or modified. Added persistence/API coverage.


- 2026-12-20: Connected the studio to the local ComfyUI FearVisualGenerator. With an explicit API-format workflow configured, the UI can queue continuity-aware still-image jobs per scene and import completed outputs as pending-review assets. Scenes without a dedicated FearBeat receive restrained psychological composition guidance rather than being skipped. Story approval is required before visual generation/import; each imported image still requires human review. Added ComfyUI environment settings and fallback-beat tests. No checkpoint/workflow file or model weights have been supplied or executed on the target machine; visual generation remains unverified.


- 2026-12-20: Added a project-scoped export playback endpoint restricted to known MP4/SRT filenames and a dashboard video player for the rendered YouTube master and vertical teaser. Added path-traversal/allowlist tests. The local dashboard can now preview the generated outputs without opening the filesystem manually.


- 2026-12-20: Added docs/WSL_ACCEPTANCE_CHECKLIST.md for the target Ubuntu/WSL operator. It covers clean CI/local checks, Ollama story generation, ComfyUI checkpoint/workflow setup, Piper Hindi voice verification, approval gates, 16:9/9:16 playback and FFprobe evidence, and social account readiness without exposing secrets. This is the handoff needed for real GPU/model acceptance; no local inference or WSL browser run is claimed by the GitHub-only work.
- 2026-12-20: Security/reliability hardening: story-production approval now checks only the newest immutable story-package revision, so approval of an older draft cannot authorize visuals for a newer pending draft. Story generation now writes each revision to a unique immutable filename; a failed database commit removes only the new revision instead of risking corruption of the previously stored package. Added a regression test for stale approval. GitHub Actions validation is pending for these commits; this is an implementation increment, not Phase 9 verification.


### Kavyansh live Hindi voice and full WSL reboot verification — 2026-12-20

**Verification source:** owner-provided execution report from kavyansh. The checks below were run on the user's WSL machine; this documentation update records that evidence and does not claim the GitHub editing session executed those commands.

- **Upstream baseline:** documentation commit `4f0f0339935798e29427f69bf9a8c30588d25385` pulled/rebased cleanly. On kavyansh, `ruff check .` passed and `pytest -q` reported **120 passed, 1 warning**.
- **Piper runtime:** `piper-tts 1.9.2` installed in `/home/mahi/piper/.venv`. The API service environment includes the Piper venv on `PATH` and `PIPER_MODEL_PATH` points to the local Hindi voice. API diagnostics report Piper ready, with executable, model configuration and model files all available. The application's output-file/length/noise CLI flags were tested against this installation.
- **Hindi voice and license:** `hi_IN-pratham-medium`, Hindi (India), single speaker, medium quality, 22,050 Hz; ONNX model approximately 63.5 MB with matching JSON configuration. Its **CC-BY-NC-SA 4.0** license is non-commercial and share-alike. The local model card is saved beside the model. Do not use this voice for monetized/commercial production unless a separately licensed voice is substituted or appropriate rights are obtained.
- **Live narration:** approved project 9 story rendered through `POST /api/v1/projects/9/voice/render-narration` → HTTP 201 in 3.54 seconds. Imported asset id 3 (`narration_track`) at `projects/9/assets/narration-v001-4aa440d6.m4a`, pending human review. Output: AAC mono, 22,050 Hz, 210.0 seconds, 384,229 bytes; SHA-256 `09f792b742562c7b717af2d907bc47b0cbffed4d3de0cb05cc34434002ddccbf`.
- **Audio validation:** four synthesized scene WAVs were 6.62, 4.64, 8.56 and 5.63 seconds; each contained non-silent speech. Mean levels were approximately −14.3, −15.2, −14.9 and −15.1 dB. Silence detection located speech at scene offsets 0, 60.07, 105.06 and 150.05 seconds, matching the 60/45/45/60-second scene timeline. FFprobe, AAC decode, volume/silence analysis and checksum were verified. **No human listening review is claimed.**
- **Persistence:** asset id 3 remained listed after API restart and after full WSL shutdown/boot; the media endpoint returned HTTP 200 with the same 384,229 bytes and SHA-256. The report notes there is no single-asset GET route at `/api/v1/projects/{id}/assets/{asset_id}` (404); verification used the project asset-list and media endpoints.
- **Full reboot/autostart:** after `wsl --shutdown` and boot, Ollama, ComfyUI and `horrorverse-api` were active; PostgreSQL was ready; ComfyUI 0.49.0 responded; diagnostics reported Ollama, ComfyUI and Piper ready; FFmpeg/FFprobe were available; API remained bound to `127.0.0.1`. This supersedes the earlier open question about ComfyUI/Ollama reboot persistence.
- **Quality limitation, not a TTS failure:** the LLM supplied only about 70–130 narration characters per 45–60-second scene. Piper therefore produced short 4.6–8.6-second speech clips, with the rest of the 210-second narration track silent but correctly aligned to the scene offsets. Improve story/narration density and pacing in Phase 3 before treating the episode as editorially complete.
- **Phase decisions:** Phase 2 is now **VERIFIED** for local runtime/model inference and reboot persistence. Phase 3 remains **IN PROGRESS**; narration density/pacing is a story-quality gap. Phase 4 remains **IN PROGRESS** because only one scene image has been generated and imported. Phase 5 remains **IN PROGRESS** because human listening review and complete sound design are outstanding. Phase 6 remains **IN PROGRESS**; a complete episode has not yet been rendered and reviewed.
- **Next owner-priority milestone:** complete one rendered horror episode. Generate/import images for all remaining scenes, review and approve the required visual and narration assets, render the 16:9 master through the approved-asset pipeline, then validate actual playback and FFprobe streams. Do not move to vertical teaser or publishing work ahead of this milestone.



### Kavyansh complete-episode validation and teaser/story quality fixes — 2026-12-20

**Owner-provided WSL evidence:** at HEAD `6f34558`, kavyansh reports `ruff check .` clean and `pytest -q` → 120 passed. Project 9's complete master was rendered at `outputs/projects/9/exports/episode-master.mp4`: 1920×1080, 24 fps, H.264 video + AAC audio, 210.0 seconds, 5,040 frames, full decode successful; SHA-256 `5dac556d3bdbe13083823b21d1c57ff4d91e3327ea9f3ad408c9e706e92df65c`. This is user-reported WSL verification, not a render executed by this GitHub editing session.

The first teaser attempt returned HTTP 409 because fewer than two approved pre-payoff frames were selected. Two defects are addressed in the following code increment:

- **Teaser duration allocation:** reserve at least a small duration for later eligible scenes, rather than allowing a long first scene to consume the complete teaser budget. Existing short-scene behavior (12 s + 3 s for a 15 s budget) is retained; a regression case covers 60/45/45/60-second scenes with a 30-second teaser budget. Caption generation continues to call the same timeline builder, preserving scene selection and timing.
- **Live story production quality:** retain permissive base Pydantic contracts for fixtures/manual packages, but enforce stricter requirements at the Ollama live-generation boundary: at least one ordered FearBeat per scene, at least one valid planted-clue/later-payoff SuspenseBeat, and narration density of at least 2 spoken words per second (120 words/minute) in every scene. Prompt guidance targets approximately 120–150 spoken words/minute. Invalid or sparse outputs enter the existing bounded validation/retry loop instead of being accepted silently.

The kavyansh teaser remains unverified until the owner pulls the fix, regenerates the story, generates and approves eligible scene stills, renders the teaser, and checks FFprobe, captions, frames and playback. Do not claim WSL tests or a successful teaser from the code push alone.



### English teaser-caption preference — 2026-12-20

**Content-language decision:** The target audience is primarily Hindi-speaking, but on-screen subtitle captions should be in English (Latin script), not Devanagari. Keep the story and spoken Piper narration in Hindi; do not change the story language to English just to obtain English captions.

- The vertical teaser caption path now translates the selected pre-payoff Hindi narration lines into concise English through the configured local Ollama model.
- Caption output uses the `.en.srt` suffix and an English end card ("Watch the full story on YouTube"). It continues to consume the same approved, checksum-verified teaser timeline used by rendering, so captions do not reveal excluded payoff scenes.
- Translation output is validated for one non-empty caption per source line and rejects Devanagari text. If Ollama translation fails, teaser rendering fails with a service error instead of silently falling back to Hindi-script captions.
- Added tests for English translation, Devanagari rejection, English CTA and existing teaser timing/spoiler behavior. The WSL operator must still pull the change and validate generated English phrasing in the rendered 9:16 teaser. This code change is not evidence of a successful WSL teaser render.



- CI evidence for the English-caption implementation: GitHub Actions run `50652478803` on commit `c593388039000c6c78af2fd6b0ddbd52887d1d56` completed successfully on Python 3.11.18. `ruff check .` → All checks passed; `pytest` → **125 passed, 1 warning**. This is CI evidence only; kavyansh must still verify live Ollama translation quality and the rendered teaser.


### Kavyansh English-captioned teaser end-to-end verification — 2026-12-20

**Verification source:** owner-provided live WSL report. On kavyansh at Git SHA `c593388` (rebased on `0c1a087`), `.venv/bin/ruff check .` → all checks passed and `.venv/bin/python -m pytest -q` → **125 passed, 1 warning** (Starlette TestClient deprecation). The same report documents the fixes included in `c593388`: remove stray subtitle metadata from the clean full-master response, serve only the English SRT in the export allowlist, map missing Ollama translation response to `OllamaError`, support configurable Ollama timeout (default 180 seconds; kavyansh systemd override 600 seconds), correct test timing to preserve both teaser captions, and update fake provider constructors for the timeout argument.

**Live project 9 teaser render:** `POST /api/v1/projects/9/render-social-teaser` returned HTTP 200. Translation plus render elapsed **23.19 seconds**. Response reports `caption_language=en` and subtitle path `outputs/projects/9/exports/social-teaser.en.srt`.

- Video: `outputs/projects/9/exports/social-teaser.mp4`, 1,302,654 bytes; SHA-256 `90f536044bc752b3bdefe8c0fa0efcd8d031cd4c5df7767d43f93fdd457b620b`.
- Streams: H.264, 1080×1920, 30 fps, plus AAC audio; both 30.000 seconds. 904 frames decoded; full decode reported `DECODE_OK`. Audio mean volume −20.5 dB, maximum 0.0 dB.
- English subtitle SRT: 275 bytes. GET `/exports/social-teaser.en.srt` → HTTP 200. GET `/exports/social-teaser.hi.srt` → HTTP 404. Video export response bytes/hash matched the on-disk file.
- Caption cues reported: 0–24 s, “Kalyani wanders in her old mansion, where she hears a bird's voice every evening.”; 24–27 s, “Kalyani runs home after an unusual protest at the bird market.”; 27–30 s, “Watch the full story on YouTube”.
- Frames extracted at 2 s, 25 s and 28.5 s were visually inspected. English captions rendered clearly in Noto Sans, with no missing-glyph boxes and no Devanagari script.
- The Hindi story and Hindi Piper narration remain unchanged; only on-screen captions use English (Latin script). Previously generated `social-teaser.hi.srt` files may remain on disk from older renders, but the endpoint no longer serves them and new renders write `.en.srt`.

**Phase status:** Phase 6 is now **VERIFIED** for the target-workstation end-to-end 16:9 master and 9:16 teaser export/decode/caption checks. Phase 8 remains **IN PROGRESS** because official social account OAuth and platform publishing have not been implemented or tested. Phase 3 remains **IN PROGRESS**: live strict story regeneration for project 10 is a separate pending verification; the earlier qwen2.5:14b attempt exceeded the 180-second default, and kavyansh now configures a 600-second service override. No successful project-10 regeneration is claimed here.



### Maya 2 Native Hindi narrator evaluation and optional provider — 2026-12-20

**Scope:** evaluated Maya 2 Native (`maya-research/maya2-native`, package/checkpoint identifiers `maya3`/`Maya3TTS`) as a commercially usable replacement candidate for the non-commercial Piper `hi_IN-pratham-medium` voice, with required male narrator **Vasant** and female narrator **Malini**. Piper remains the production default; this increment adds an optional, replaceable provider and real evaluation evidence only.

- **Isolated runtime and licensing:** Maya was installed in its own `/home/mahi/maya3-venv` (Python 3.12, `maya3==0.1.0` editable from `/home/mahi/maya2-native` at commit `c6b376868e268551d065c4206193e96257bef4a1`, `torch==2.8.0+cu128`, `transformers==5.6.2`, `speechbrain==1.1.2`, `soundfile==0.14.0`). Piper's `/home/mahi/piper/.venv` and the HORRORVERSE app `.venv` were left intact. Weights and generated audio remain outside Git. License review: Maya weights and inference engine are Apache-2.0; upstream Qwen3-1.7B-Base and SpeechBrain ECAPA-TDNN are Apache-2.0; Kyutai Mimi is CC-BY-4.0 (attribution required). These permit commercial use subject to notice/attribution obligations; Piper's CC-BY-NC-SA 4.0 voice remains unsuitable for monetized production. Full model card, attribution text and responsible-use notes: `docs/MAYA2_NATIVE_VOICE_MODEL_CARD.md`.
- **Real Hindi samples (same 228-character horror narration text, `seed=1234`, `max_seats=1`, `normalize=True`, GPU idle):**
  - **Vasant:** `/home/mahi/maya-work/samples/vasant-hindi-horror.wav` — RIFF/WAV PCM16, 24,000 Hz mono, 752,684 bytes, **15.68 s**. Cold first run: model load/warmup 314.86 s, generation 84.21 s (one-time kernel/codec compilation included). Peak PyTorch allocated/reserved 9,214.8/9,556.7 MiB; external `nvidia-smi` peak **9,233 MiB / 12,282 MiB**; GPU freed to 10 MiB after process exit. Median F0 134.2 Hz (mean 139.6, p10–p90 98.1–188.9, std 35.3 Hz, pitch range 11.34 semitones); median spectral centroid 857.3 Hz; peak −7.94 dBFS, RMS −24.0 dBFS; no clipping.
  - **Malini:** `/home/mahi/maya-work/samples/malini-hindi-horror.wav` — RIFF/WAV PCM16, 24,000 Hz mono, 821,804 bytes, **17.12 s**. Warm run: load 29.39 s, generation **4.56 s** (RTF 0.266); same 9,214.8/9,556.7 MiB PyTorch peak and 9,233 MiB external peak. Median F0 197.1 Hz (mean 201.9, p10–p90 146.1–268.4, std 47.3 Hz, pitch range 10.52 semitones); median spectral centroid 1,216.5 Hz; peak −9.73 dBFS, RMS −24.97 dBFS; no clipping.
  - **Objective comparison with Piper baseline:** same text through `hi_IN-pratham-medium` (`/home/mahi/maya-work/samples/piper-hindi-horror.wav`, 22,050 Hz mono PCM16, 15.592 s, CPU generation 1.112 s) measured median F0 108.2 Hz, centroid 1,228.5 Hz, pitch range 5.86 semitones. Thus Vasant is clearly differentiated from Malini (62.9 Hz lower median, darker timbre) and more expressive in pitch than Piper, **but Vasant is not lower-pitched/deeper than the existing Piper voice by median F0**; whether Vasant sounds “genuinely deep” and whether either voice sounds natural/cinematic in Hindi **must be decided by human listening review, which has not been performed**. No claim of successful Hindi pronunciation/quality review is made from these measurements. Malini’s warm startup includes preparing all 20 upstream built-in voices; each HORRORVERSE scene spawns a fresh isolated worker and pays that ~29 s warm load once per scene.
- **HORRORVERSE integration:** added `MayaTTSProvider` and worker [maya_tts_worker.py](../src/horrorverse/maya_tts_worker.py); settings `TTS_PROVIDER` (default `piper`), `MAYA_PYTHON_EXECUTABLE`, `MAYA_MODEL_ID`, `MAYA_DEFAULT_VOICE=Vasant`, `MAYA_LANGUAGE=hi`, `MAYA_MAX_SEATS=1`, `MAYA_TIMEOUT_SECONDS=900`, optional `MAYA_WORKER_SCRIPT`; optional `voice` selection (`Vasant`/`Malini`) on preview and narration endpoints; narration pipeline protocol typing; source metadata `local_maya`; diagnostics `maya` block and `selected_tts_provider`; `.env.example` and model-card documentation. Existing Piper behavior, scene timing, FFmpeg mixing and approval gates are unchanged. Each synthesis runs Maya in a subprocess that exits afterward, preventing VRAM overlap with Ollama/ComfyUI.
- **Live API acceptance evidence on kavyansh (temporary Maya systemd drop-in, then reverted):** `GET /api/v1/diagnostics/local-runtime` → `selected_tts_provider=maya`, `maya.status=ready`, Piper still ready. `POST /api/v1/voice/preview` with `voice=Malini` → HTTP 200 in 29.34 s; 24 kHz mono PCM16 WAV, 5.120 s, 245,804 bytes, SHA-256 `73b2c059c8256f093a852aedf2b11617c14f24200fee45213a61ed317a3328a5`. `POST /api/v1/projects/9/voice/render-narration` with approved 4-scene project 9 story and `voice=Vasant` → HTTP 201 in 117.41 s; asset id 7 `projects/9/assets/narration-v002-86c9ad38.m4a`, metadata `source=local_maya`, `tts_provider=maya`, `voice=Vasant`, `review_status=pending`; AAC mono 24 kHz, 210.0 s, 322,839 bytes, SHA-256 `f0004bf600457d40751c60403d649d4b2f8666dca250211ea7925a1463f8b516`. Scene WAVs: 6.00, 4.56, 7.52, 4.16 s at 24 kHz mono PCM16; FFmpeg detected speech at 0, 60.005, 105.005, 150.005 s matching the 60/45/45/60 s scene timeline; full AAC decode return code 0 (`mean_volume −34.3 dB`, `max_volume −7.2 dB`). After API restart, asset list still contained id 7 and media endpoint returned the same SHA-256/bytes. The temporary drop-in was removed and API restarted: diagnostics returned `selected_tts_provider=piper`, Piper `ready`, Maya `not_configured`; Piper preview returned HTTP 200 in 0.81 s. The pending Maya asset has not been approved or substituted for the approved Piper narration.
- **Checks:** on kavyansh `.venv/bin/ruff check .` → all checks passed; `.venv/bin/python -m pytest -q` → **137 passed, 1 warning** (Starlette TestClient deprecation). CI validation of the pushed commit remains pending at the time of writing.
- **Phase status:** Phase 5 (audio/voice) remains **IN PROGRESS** pending human listening review of the Maya samples and the real narration asset, plus complete sound design. Phase 3 story-regeneration and project-10 status are unchanged. Decision gate: do not switch `TTS_PROVIDER` default to Maya until the owner listens to both Vasant and Malini samples (and the project 9 narration), confirms Vasant is sufficiently deep/cinematic and Hindi pronunciation is acceptable, and confirms the Apache-2.0/CC-BY-4.0 notices are included in published deliverables.

### Image-to-video hardware/model feasibility report — 2026-12-20

**Scope:** produced the requested image-to-video hardware/model feasibility report using the verified kavyansh workstation inventory. **No video model weights were downloaded, no custom nodes were installed, no animation code/provider/dashboard work was implemented, and the existing Hindi narration pipeline and Piper default were not changed.** Full report: [IMAGE_TO_VIDEO_FEASIBILITY_REPORT.md](IMAGE_TO_VIDEO_FEASIBILITY_REPORT.md) (the report itself is the deliverable for this increment).

- **Verified kavyansh baseline:** WSL 2 Ubuntu 24.04, kernel `6.18.58.1-microsoft-standard-WSL2`, NVIDIA GeForce RTX 4080 Laptop GPU with **12,282 MiB VRAM** (driver 617.42), ~27 GiB WSL-visible RAM, 16 GiB swap, 8 logical CPUs, `/` 1007G total / 310G used / **647G available** (`df -h`). ComfyUI `/home/mahi/ComfyUI` is **0.49.0** at commit `3c78661`, `.venv` `torch 2.16.0+cu132` sees CUDA, `custom_nodes` has **no third-party nodes**, and only the still-image checkpoint `models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors` (~2 GB) plus stock placeholders is installed; **no video models are installed**. Existing workflow is only `fear_still_api.json` (768×512, 25 steps, `dpmpp_2m`/`karras`, ~7–10 s still render).
- **Verified local ComfyUI capability:** ComfyUI 0.49.0 already bundles native Wan nodes (`Wan22ImageToVideoLatent`, `WanCameraImageToVideo`, `Wan22FunControlToVideo`, `WanVaceToVideo`, `WanAnimate2ToVideo`, etc.), `WanCameraEmbedding` camera presets, and templates including `video_wan2_2_5B_ti2v.json`, `video_wan2_2_5B_fun_control.json`, `video_wan2_2_14B_fun_camera.json`, `video_wan_animate2.json`, and `video_ltx2_5_i2v.json`. The strict local 5B TI2V template uses only native nodes (no custom nodes) and points to `wan2.2_ti2v_5B_fp16.safetensors`, `wan2.2_vae.safetensors`, and `umt5_xxl_fp8_e4m3fn_scaled.safetensors`; its defaults are 1280×704, 121 frames, 20 steps, CFG 5, `uni_pc`/`simple`, shift 8. There is no bundled 5B Fun Camera template; the bundled Fun Camera template is 14B-only.
- **Candidate comparison in report:** `Wan2.2-TI2V-5B` (Apache-2.0; official 720P 24 fps 121 frames/5 s; official weight files 34.18 GB, ComfyUI minimal repackaged set **18.14 GB / 16.90 GiB**; official ComfyUI docs say 5B should fit well on 8 GB VRAM with native offloading, standalone CLI says at least 24 GB with offload flags; official claim under 9 min for 5 s 720P on a consumer GPU; 12 GB local execution unverified), `Wan2.2-Fun-5B-Control-Camera` (Apache-2.0, ~24.67 GB weight files, explicit pan/zoom but no native 5B ComfyUI template/repackaged file found), `Wan2.2-Fun-A14B-Control-Camera` (Apache-2.0, ComfyUI fp8 minimal set 37.59 GB; official RTX 4090D 24 GB 640×640 81-frame measurements: fp8 84% VRAM ~536 s/~513 s, with 4-step LoRA 89% VRAM ~108 s/~71 s; 14B not 12 GB baseline), `Wan2.2-I2V-A14B` (Apache-2.0; official single-GPU minimum 80 GB VRAM; ComfyUI fp8 35.58 GB/fp16 64.15 GB), `Wan2.2-Animate-2-14B` (Apache-2.0; reference image + driving video character animation; official repo ~82.50 GB; default 8× A800; future option only), `LTX-2.5` (gated, custom `ltx-2.x-community-license-agreement`, $10M annual revenue threshold for paid commercial agreement; 22B DiT + Gemma 4 12B text encoder; minimal int8 set ~38.71 GB, bf16 ~70.12 GB; not baseline), `Wan2.1-VACE-1.3B` (Apache-2.0, ~19.02 GB, 480P recommended, reference/editing experiment only), `HunyuanVideo-I2V` (custom Tencent license, 60 GB minimum at 720p, excluded), `CogVideoX-5b-I2V` (custom license, 720×480 only, 8 fps, excluded), and `FramePack` (Apache-2.0 repo license, 13B, >=6 GB minimum but >30 GB download, desktop Gradio/no official ComfyUI integration, fallback only).
- **Recommendation and approval gate:** report recommends **`Wan2.2-TI2V-5B`** as the only named model for explicit owner approval, with a controlled download of the three ComfyUI-repackaged files (~18.14 GB total) after approval, followed by a measured real three-shot local proof and FFmpeg assembly with existing Hindi narration. No other candidate is approved. All quality, VRAM, latency, camera-adherence and character-consistency conclusions remain explicitly marked as estimates/unverified until actual local inference and human review occur.
- **Checks:** on kavyansh at post-upload working tree: `.venv/bin/ruff check .` → **All checks passed!**; `.venv/bin/python -m pytest -q` → **137 passed, 1 warning in 6.03s** (pre-existing Starlette/httpx `TestClient` deprecation warning). No test code or runtime code was changed by this increment; only documentation was added/updated.
- **Phase status:** Phase 2 remains **VERIFIED** for its existing Ollama/ComfyUI-still/Piper runtime evidence only; image-to-video animation is **not** implemented or verified. Phase 4 and Phase 5 status remain **IN PROGRESS** with no change to narration or Piper default. The owner must explicitly approve a named model before any weight download, custom-node installation, or animation implementation.

### Wan2.2-TI2V-5B approved feasibility smoke test — 2026-12-20

**Scope:** after explicit owner approval, downloaded and verified only the three approved ComfyUI-repackaged Wan2.2-TI2V-5B model files outside Git, stopped `ollama.service` during inference, and ran one real native-workflow 704×480, 49-frame smoke test. No custom nodes were installed, no application code/configuration or Piper/Maya/narration defaults were changed, no 720p/121 run was attempted, and no weights, generated media, credentials, or logs were committed. Full post-test addendum: [IMAGE_TO_VIDEO_FEASIBILITY_REPORT.md](IMAGE_TO_VIDEO_FEASIBILITY_REPORT.md) section 12.

**Verified downloads (outside Git, total 18,144,966,705 bytes / 18.14 GB):**

| File | ComfyUI path | Size (bytes) | SHA-256 |
|---|---|---:|---|
| `wan2.2_ti2v_5B_fp16.safetensors` | `/home/mahi/ComfyUI/models/diffusion_models/` | 9,999,658,848 | `456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e` |
| `wan2.2_vae.safetensors` | `/home/mahi/ComfyUI/models/vae/` | 1,409,400,960 | `e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | `/home/mahi/ComfyUI/models/text_encoders/` | 6,735,906,897 | `c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68` |

All three came from official pinned `Comfy-Org` Hugging Face commits (`Wan-2.2` `5df3a4a3ed0628002308022198249dbbbd045d09`; `Wan-2.1` `d6258323e18f14c60d37899da97ca555f3118259`) with `apache-2.0` license metadata; upstream reference `Wan-AI/Wan2.2-TI2V-5B` at `921dbaf3f1674a56f47e83fb80a34bac8a8f203e`. Download metadata and license notices remain outside Git at `/home/mahi/horror/smoke-tests/wan22_ti2v_5b_480p49_20261220/logs/`.

**Measured outcome — FAILED, no output video:** the native `video_wan2_2_5B_ti2v.json` API workflow (704×480, 49 frames, 20 steps, CFG 5.0, `uni_pc`/`simple`, shift 8.0, FPS 24, seed `898471028164125`; input still SHA-256 `1a869305e8db127d2d83e11cccc8643978a415807f0d93076a3ea9fe2b7dfcef`) accepted prompt `0ce15beb-9e10-4e8d-82e2-24afcc0e5b10` at `2026-12-20T17:59:09.476291Z`. ComfyUI staged all three models with `Model storage policy: fast_disk=False` (DynamicVRAM 1344 MB VAE, 6419 MB text encoder, 9535 MB diffusion; startup pinned memory 23971 MB), then failed at `17:59:26` UTC (approx. 17 s after acceptance) during the first sampling step with `HostBuffer.read_file_slice failed` followed by sticky `CUDA error: out of memory` / `CUDA_ERROR_OUT_OF_MEMORY` and `[ERROR] Got an OOM, unloading all loaded models.` The prompt worker crashed and left the queue stuck until restart.

- **Resource peaks:** available WSL RAM minimum **9.235 GiB**; WSL memory used peak **18.175 GiB**; ComfyUI `MemoryCurrent` peak **17.735 GiB**; swap max **3.4 MiB** (max 5 s/10 s delta 2.9/3.1 MiB); GPU VRAM peak **10,647 MiB of 12,282 MiB**; GPU utilization peak **60%**; temperature **66 °C**; power **95.08 W**. Monitor ran 671.26 s / 572 samples with `aborted=false`; safety thresholds (4 GiB available RAM, 256 MiB/5 s or 512 MiB/10 s swap growth) were not reached.
- **Output validation:** no `wan_smoke*` output file exists; FFprobe, full-decode, frame-count, FPS/codec, and visual-quality review were **not performed**. No cold generation time exists because generation never completed.
- **Recovery:** full journal saved to `/home/mahi/horror/smoke-tests/wan22_ti2v_5b_480p49_20261220/logs/comfyui_journal_run.log`; `comfyui.service` restarted 18:10:19 UTC and ready 18:10:33 UTC (PID `265248`, healthy, queue/history empty, GPU back to 194 MiB, WSL available RAM 26,323 MiB); `ollama.service` restored 18:10:42 UTC with no model loaded. Evidence summary saved outside Git as `logs/failure_summary.md`.
- **Checks:** on kavyansh at the post-upload working tree, `.venv/bin/ruff check .` → **All checks passed!**; `.venv/bin/python -m pytest -q` → **137 passed, 1 warning** (pre-existing Starlette/httpx `TestClient` deprecation warning). No test or runtime code was changed by this increment; only documentation was updated.
- **Recommendation and phase status:** **NO-GO for 720p/121.** The lower-cost approved 480p/49 smoke test failed with OOM at the first sampling step, and 720p/121 was not attempted. Phase 2 remains **VERIFIED** for existing Ollama/ComfyUI-still/Piper runtime evidence only; image-to-video animation remains **NOT IMPLEMENTED / NOT VERIFIED**. Phase 4 and Phase 5 remain **IN PROGRESS**; narration/Piper/Maya defaults are unchanged.

