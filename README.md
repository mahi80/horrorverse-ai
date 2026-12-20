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

- API docs: http://127.0.0.1:8000/docs
- API health: http://127.0.0.1:8000/health
- PostgreSQL connection health: http://127.0.0.1:8000/health/database

## GPU models

The installer deliberately does not install PyTorch / Diffusers or download model weights. GPU packages are large and CUDA wheel compatibility must be selected for the current NVIDIA driver. See `docs/ubuntu-setup.md`.

## Development

```bash
source .venv/bin/activate
pytest
ruff check .
```
