#!/usr/bin/env bash
# HORRORVERSE AI - WSL Ubuntu environment check
# Read-only diagnostics. Optional --publish commits and pushes the report.
set -Eeuo pipefail

PUBLISH=false
if [[ "${1:-}" == "--publish" ]]; then
  PUBLISH=true
elif [[ $# -gt 0 ]]; then
  echo "Usage: $0 [--publish]"
  exit 2
fi

TIMESTAMP="$(date '+%Y%m%d_%H%M%S_%Z')"
LOG_DIR="logs/system-checks"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/ubuntu-check-$TIMESTAMP.log"

# Preserve terminal output so the completed log can be committed after tee closes.
exec 3>&1 4>&2
exec > >(tee "$LOG_FILE") 2>&1

echo "============================================================"
echo "HORRORVERSE AI - UBUNTU / WSL SYSTEM CHECK"
echo "Started: $(date --iso-8601=seconds)"
echo "Host: $(hostname)"
echo "Log: $LOG_FILE"
echo "============================================================"

echo
echo ">>> OPERATING SYSTEM"
cat /etc/os-release 2>/dev/null || uname -a

echo
echo ">>> POSTGRESQL CLIENT"
if command -v psql >/dev/null 2>&1; then psql --version; else echo "psql not found"; fi

echo
echo ">>> POSTGRESQL READINESS"
if command -v pg_isready >/dev/null 2>&1; then pg_isready; else echo "pg_isready not found"; fi

echo
echo ">>> POSTGRESQL SERVICE STATUS"
if command -v service >/dev/null 2>&1; then service postgresql status || true; else echo "service command not found"; fi

echo
echo ">>> POSTGRESQL DATABASE LIST"
if command -v sudo >/dev/null 2>&1 && command -v psql >/dev/null 2>&1; then
  sudo -u postgres psql -c '\\l' 2>&1 || echo "Database listing failed; check PostgreSQL service and permissions."
else
  echo "sudo or psql not found; database list skipped"
fi

echo
echo ">>> PYTHON"
if command -v python3 >/dev/null 2>&1; then python3 --version; else echo "python3 not found"; fi

echo
echo ">>> PIP"
if command -v python3 >/dev/null 2>&1; then python3 -m pip --version 2>&1 || true; else echo "python3 not found; pip check skipped"; fi

echo
echo ">>> FFMPEG"
if command -v ffmpeg >/dev/null 2>&1; then ffmpeg -version 2>&1 | head -n 1 || true; else echo "ffmpeg not found"; fi

echo
echo ">>> GPU / NVIDIA"
if command -v nvidia-smi >/dev/null 2>&1; then nvidia-smi || true; else echo "nvidia-smi not found (GPU passthrough may not be configured)"; fi

echo
echo "============================================================"
echo "Finished: $(date --iso-8601=seconds)"
echo "Saved log: $LOG_FILE"
echo "============================================================"

# Close tee and restore terminal before optionally publishing the finished report.
exec 1>&3 2>&4
exec 3>&- 4>&-

if [[ "$PUBLISH" == true ]]; then
  echo
  echo ">>> PUBLISHING DIAGNOSTIC REPORT TO GITHUB"
  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "ERROR: Run this command from inside your cloned HORRORVERSE AI Git repository."
    exit 1
  fi

  BRANCH="$(git branch --show-current)"
  if [[ -z "$BRANCH" ]]; then
    echo "ERROR: Could not determine the current Git branch (detached HEAD)."
    exit 1
  fi
  if ! git remote get-url origin >/dev/null 2>&1; then
    echo "ERROR: Git remote 'origin' is not configured."
    exit 1
  fi

  echo "Review the report before publishing: $LOG_FILE"
  echo "The report can contain your Ubuntu hostname, database names, and hardware details."
  read -r -p "Commit and push this diagnostic log to origin/$BRANCH? [y/N] " CONFIRM
  if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Publishing cancelled. Report remains local: $LOG_FILE"
    exit 0
  fi

  git add -- "$LOG_FILE"
  if git diff --cached --quiet; then
    echo "No new report changes to commit."
    exit 0
  fi
  git commit -m "Add Ubuntu system check report $TIMESTAMP"
  git push -u origin "$BRANCH"
  echo "Report committed and pushed: $LOG_FILE"
else
  echo
  echo "Report is local only. To review and publish it to GitHub, run:"
  echo "./scripts/ubuntu-system-check.sh --publish"
fi
