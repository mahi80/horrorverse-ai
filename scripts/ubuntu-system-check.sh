#!/usr/bin/env bash
# HORRORVERSE AI - WSL Ubuntu environment check
# Read-only diagnostics. Does not install, start, stop, or modify services.
set -u

TIMESTAMP="$(date '+%Y%m%d_%H%M%S_%Z')"
LOG_DIR="logs/system-checks"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/ubuntu-check-$TIMESTAMP.log"

# Record all output in the timestamped log and show it in the terminal.
exec > >(tee "$LOG_FILE") 2>&1

echo "============================================================"
echo "HORRORVERSE AI - UBUNTU / WSL SYSTEM CHECK"
echo "Started: $(date --iso-8601=seconds)"
echo "Host: $(hostname)"
echo "Log: $LOG_FILE"
echo "============================================================"

run_check() {
  local label="$1"
  shift
  echo
  echo ">>> $label"
  if "$@"; then
    echo "[OK] $label"
  else
    local status=$?
    echo "[INFO] $label returned exit code $status"
  fi
}

echo
echo ">>> OPERATING SYSTEM"
cat /etc/os-release 2>/dev/null || uname -a

echo
echo ">>> POSTGRESQL CLIENT"
if command -v psql >/dev/null 2>&1; then
  psql --version
else
  echo "psql not found"
fi

echo
echo ">>> POSTGRESQL READINESS"
if command -v pg_isready >/dev/null 2>&1; then
  pg_isready
else
  echo "pg_isready not found"
fi

echo
echo ">>> POSTGRESQL SERVICE STATUS"
if command -v service >/dev/null 2>&1; then
  service postgresql status
else
  echo "service command not found"
fi

echo
echo ">>> POSTGRESQL DATABASE LIST"
if command -v sudo >/dev/null 2>&1 && command -v psql >/dev/null 2>&1; then
  sudo -n -u postgres psql -c '\\l' 2>&1 || {
    echo "Could not list databases non-interactively."
    echo "If needed, run manually: sudo -u postgres psql -c '\\\\l'"
  }
else
  echo "sudo or psql not found; database list skipped"
fi

echo
echo ">>> PYTHON"
if command -v python3 >/dev/null 2>&1; then
  python3 --version
else
  echo "python3 not found"
fi

echo
echo ">>> PIP"
if command -v python3 >/dev/null 2>&1; then
  python3 -m pip --version 2>&1 || true
else
  echo "python3 not found; pip check skipped"
fi

echo
echo ">>> FFMPEG"
if command -v ffmpeg >/dev/null 2>&1; then
  ffmpeg -version 2>&1 | head -n 1
else
  echo "ffmpeg not found"
fi

echo
echo ">>> GPU / NVIDIA"
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi
else
  echo "nvidia-smi not found (GPU passthrough may not be configured)"
fi

echo
echo "============================================================"
echo "Finished: $(date --iso-8601=seconds)"
echo "Saved log: $LOG_FILE"
echo "============================================================"
