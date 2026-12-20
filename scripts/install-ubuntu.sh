#!/usr/bin/env bash
# HORRORVERSE AI - Ubuntu / WSL bootstrap installer
# Installs system packages and the Python project environment.
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! grep -qi 'ubuntu' /etc/os-release; then
  echo "This installer currently supports Ubuntu / Ubuntu on WSL."
  exit 1
fi

if ! command -v sudo >/dev/null 2>&1 && [[ "$(id -u)" -ne 0 ]]; then
  echo "Please install sudo or run this script as root."
  exit 1
fi

run_root() {
  if [[ "$(id -u)" -eq 0 ]]; then "$@"; else sudo "$@"; fi
}

echo "============================================================"
echo "HORRORVERSE AI - UBUNTU INSTALLER"
echo "Started: $(date --iso-8601=seconds)"
echo "Repository: $ROOT_DIR"
echo "============================================================"

echo
echo ">>> Installing Ubuntu system dependencies"
run_root apt-get update
run_root apt-get install -y \
  build-essential \
  ca-certificates \
  ffmpeg \
  git \
  libpq-dev \
  postgresql \
  postgresql-contrib \
  python3 \
  python3-pip \
  python3-venv

echo
echo ">>> Starting PostgreSQL"
if command -v sudo >/dev/null 2>&1 && [[ "$(id -u)" -ne 0 ]]; then
  sudo service postgresql start
else
  service postgresql start
fi

echo
echo ">>> Checking Python version"
python3 - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit("HORRORVERSE AI requires Python 3.11 or newer.")
print(f"Python {sys.version.split()[0]} OK")
PY

echo
echo ">>> Creating project virtual environment"
if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi

echo
echo ">>> Installing project and development dependencies"
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/python -m pip install -e ".[dev]"

echo
echo ">>> Verifying PostgreSQL, FFmpeg and Python packages"
pg_isready
psql --version
ffmpeg -version | head -n 1
.venv/bin/python - <<'PY'
import fastapi, sqlalchemy, psycopg, alembic
print("FastAPI:", fastapi.__version__)
print("SQLAlchemy:", sqlalchemy.__version__)
print("Psycopg:", psycopg.__version__)
print("Alembic:", alembic.__version__)
PY

echo
echo ">>> Running test suite"
.venv/bin/python -m pytest

echo
echo "============================================================"
echo "HORRORVERSE AI INSTALLATION COMPLETED"
echo "Finished: $(date --iso-8601=seconds)"
echo
echo "Activate environment: source .venv/bin/activate"
echo "Start API: uvicorn horrorverse.api:app --reload"
echo "============================================================"
