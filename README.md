# HORRORVERSE AI

Local-first AI horror story production studio for complete YouTube horror films and promotional Instagram/Facebook Reels. Designed to start on a 12 GB NVIDIA GPU laptop.

## One-command setup

Initial clone:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd horrorverse-ai
```

Every subsequent update and setup run:

```bash
cd ~/horrorverse-ai && git pull && chmod +x scripts/install-ubuntu.sh && ./scripts/install-ubuntu.sh
```

The Ubuntu installer installs PostgreSQL, FFmpeg and Python build tools; provisions a local `horrorverse` database and `horrorverse_app` role; generates a random local database password in a permission-restricted `.env`; installs the Python project and development dependencies; tests the database connection; and runs the test suite.

The installer never prints the generated password. The `.env` file is ignored by Git and must never be committed. At the end, you can choose whether to commit and push the non-secret timestamped install log.

## Run the API

```bash
source .venv/bin/activate
uvicorn horrorverse.api:app --reload
```

- Studio dashboard: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs
- API health: http://127.0.0.1:8000/health
- PostgreSQL connection health: http://127.0.0.1:8000/health/database

## Persistent API and database

The API now supports persistent project, character and scene records. After updating the repository, apply the initial database schema:

```bash
source .venv/bin/activate
alembic upgrade head
```

Open `/docs` to try the endpoints:

- `POST /api/v1/projects`, `GET /api/v1/projects`, `GET /api/v1/projects/{id}`, `PATCH /api/v1/projects/{id}`, `DELETE /api/v1/projects/{id}`
- `/api/v1/projects/{id}/characters` — create, list, update and delete characters.
- `/api/v1/projects/{id}/scenes` — create, list, update and delete scenes.

Run the automated tests with `pytest`. Persistence tests use an isolated in-memory SQLite database and do not modify the local PostgreSQL database.

See `docs/LOCAL_STUDIO.md` for the project-to-story-to-visual-review-to-narration-to-render workflow. Local Ollama, ComfyUI and Piper model/workflow assets must be installed/configured separately; the installer does not download them.

## GPU models

The installer deliberately does not install PyTorch / Diffusers or download model weights. GPU packages are large and CUDA wheel compatibility must be selected for the current NVIDIA driver. See `docs/ubuntu-setup.md`.

## Development

```bash
source .venv/bin/activate
pytest
ruff check .
```


## Realistic horror and social campaign planning

Structured story packages now support a realism bible and suspense map: grounded settings, believable routines and motives, supernatural rules, planted clues, unanswered viewer questions and later payoffs. The Ollama prompt is tuned for natural dialogue, slow-burn psychological suspense and earned reveals. Generated stories are fiction and must not be falsely presented as verified real events.

After the full episode has a canonical YouTube URL, preview platform-specific teaser scripts and captions:

- `POST /api/v1/social-campaign/preview`
- See `docs/STORY_REALISM_AND_SOCIAL_CAMPAIGNS.md`

The campaign prepares one vertical teaser concept for YouTube Shorts, Facebook Reels and Instagram Reels. Facebook and Shorts carry the direct full-episode URL; Instagram points viewers to the profile bio link. Publishing still requires official OAuth setup, platform adapters and explicit approval for each post. No social account is connected or content uploaded by this preview feature.
