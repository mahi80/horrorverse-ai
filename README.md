# HORRORVERSE AI

Local-first AI horror story production studio for complete YouTube horror films and promotional Instagram/Facebook Reels. Designed to start on a 12 GB NVIDIA GPU laptop.

## Quick start — Ubuntu / WSL 2

Clone once:

```bash
git clone https://github.com/mahi80/horrorverse-ai.git
cd horrorverse-ai
```

For every later update, use:

```bash
cd ~/horrorverse-ai && git pull
```

Install system and Python dependencies:

```bash
chmod +x scripts/install-ubuntu.sh
./scripts/install-ubuntu.sh
```

The installer:
- Installs PostgreSQL, FFmpeg, Git, Python venv/build tools and PostgreSQL headers using Ubuntu apt.
- Starts PostgreSQL.
- Creates `.venv` if needed.
- Installs HORRORVERSE AI in editable mode with development tools.
- Installs SQLAlchemy, Psycopg 3 and Alembic for PostgreSQL integration.
- Runs a final environment check.

It does not create a database, set passwords, overwrite your environment file, or install large GPU model packages automatically.

## Run the app

After installation:

```bash
source .venv/bin/activate
uvicorn horrorverse.api:app --reload
```

Open `http://127.0.0.1:8000/docs`.

## Verify your machine

```bash
./scripts/ubuntu-system-check.sh
```

Publish a timestamped diagnostic report to GitHub only after reviewing and confirming:

```bash
./scripts/ubuntu-system-check.sh --publish
```

## GPU models

The installer intentionally does not install PyTorch / Diffusers automatically. GPU wheels are large and the correct CUDA build should be selected after verifying your NVIDIA driver and CUDA compatibility. See `docs/ubuntu-setup.md`.

## Development

```bash
source .venv/bin/activate
pytest
ruff check .
```
