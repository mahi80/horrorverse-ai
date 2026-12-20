#!/usr/bin/env bash
# HORRORVERSE AI - repeatable Ubuntu / WSL bootstrap.
# Installs packages, provisions a local PostgreSQL role/database, writes .env,
# tests the DB connection, runs tests, and optionally commits a safe install log.
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
STAMP="$(date '+%Y%m%d_%H%M%S_%Z')"
LOG_DIR="logs/system-checks"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/install-$STAMP.log"
exec 3>&1 4>&2
exec > >(tee "$LOG_FILE") 2>&1

if ! grep -qi 'ubuntu' /etc/os-release; then
  echo "This installer supports Ubuntu / Ubuntu on WSL only."
  exit 1
fi
if ! command -v sudo >/dev/null 2>&1 && [[ "$(id -u)" -ne 0 ]]; then
  echo "Please install sudo or run as root."
  exit 1
fi

run_root() {
  if [[ "$(id -u)" -eq 0 ]]; then "$@"; else sudo "$@"; fi
}

echo "HORRORVERSE AI INSTALL - $STAMP"
echo "Repository: $ROOT_DIR"

echo
echo ">>> Installing Ubuntu system dependencies"
run_root apt-get update
run_root apt-get install -y build-essential ca-certificates ffmpeg git libpq-dev \
  postgresql postgresql-contrib python3 python3-pip python3-venv

echo
echo ">>> Starting PostgreSQL"
if [[ "$(id -u)" -eq 0 ]]; then
  service postgresql start
else
  sudo service postgresql start
fi
pg_isready

echo
echo ">>> Checking Python version"
python3 - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit("HORRORVERSE AI requires Python 3.11 or newer.")
print(f"Python {sys.version.split()[0]} OK")
PY

echo
echo ">>> Creating/updating local PostgreSQL application role and database"
DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
SQL="DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'horrorverse_app') THEN CREATE ROLE horrorverse_app LOGIN; END IF; END \$\$; ALTER ROLE horrorverse_app WITH LOGIN PASSWORD '$DB_PASSWORD';"
if [[ "$(id -u)" -eq 0 ]]; then
  runuser -u postgres -- psql -v ON_ERROR_STOP=1 -c "$SQL"
  runuser -u postgres -- psql -tAc "SELECT 1 FROM pg_database WHERE datname='horrorverse' " | grep -q 1 || runuser -u postgres -- createdb -O horrorverse_app horrorverse
else
  sudo -u postgres psql -v ON_ERROR_STOP=1 -c "$SQL"
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='horrorverse' " | grep -q 1 || sudo -u postgres createdb -O horrorverse_app horrorverse
fi

echo
echo ">>> Writing local database connection to .env (never committed)"
.venv_placeholder=""
export HORRORVERSE_DB_PASSWORD="$DB_PASSWORD"
python3 - <<'PY'
import os
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text().splitlines() if env_path.exists() else []
key = "DATABASE_URL"
value = f"postgresql+psycopg://horrorverse_app:{os.environ['HORRORVERSE_DB_PASSWORD']}@localhost:5432/horrorverse"
updated = False
for index, line in enumerate(lines):
    if line.startswith(f"{key}="):
        lines[index] = f"{key}={value}"
        updated = True
        break
if not updated:
    lines.append(f"{key}={value}")
env_path.write_text("\n".join(lines).rstrip() + "\n")
env_path.chmod(0o600)
PY
unset HORRORVERSE_DB_PASSWORD DB_PASSWORD

echo
echo ">>> Creating project virtual environment"
if [[ ! -d .venv ]]; then python3 -m venv .venv; fi

echo
echo ">>> Installing project and development dependencies"
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/python -m pip install -e ".[dev]"

echo
echo ">>> Verifying PostgreSQL connection, FFmpeg and libraries"
.venv/bin/python - <<'PY'
from horrorverse.database import check_database_connection
if not check_database_connection():
    raise SystemExit("PostgreSQL connection failed. Check the local service and .env.")
print("PostgreSQL application connection: OK")
import fastapi, sqlalchemy, psycopg, alembic
print("FastAPI:", fastapi.__version__)
print("SQLAlchemy:", sqlalchemy.__version__)
print("Psycopg:", psycopg.__version__)
print("Alembic:", alembic.__version__)
PY
psql --version
ffmpeg -version | head -n 1

echo
echo ">>> Running test suite"
.venv/bin/python -m pytest

echo
echo "============================================================"
echo "HORRORVERSE AI INSTALLATION COMPLETED"
echo "Finished: $(date --iso-8601=seconds)"
echo "Local database: horrorverse (role: horrorverse_app)"
echo "Secret connection string stored in .env; do not share or commit it."
echo "Activate: source .venv/bin/activate"
echo "Start API: uvicorn horrorverse.api:app --reload"
echo "Database health: http://127.0.0.1:8000/health/database"
echo "============================================================"

# Restore terminal before asking whether to publish the non-secret install log.
exec 1>&3 2>&4
exec 3>&- 4>&-
echo
if git rev-parse --is-inside-work-tree >/dev/null 2>&1 && git remote get-url origin >/dev/null 2>&1; then
  read -r -p "Commit and push this installation log to GitHub? [y/N] " CONFIRM
  if [[ "$CONFIRM" =~ ^[Yy]$ ]]; then
    git add -- "$LOG_FILE"
    if ! git diff --cached --quiet; then
      git commit -m "Add Ubuntu installation report $STAMP"
      git push -u origin "$(git branch --show-current)"
    fi
  else
    echo "Install log kept locally: $LOG_FILE"
  fi
else
  echo "No Git origin found; install log kept locally: $LOG_FILE"
fi
