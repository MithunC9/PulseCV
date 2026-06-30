#!/usr/bin/env bash
#
# PulseCV — one-command dev launcher.
# Starts the FastAPI backend (uvicorn, :8000) and the Vite frontend (:5173),
# and shuts both down cleanly on Ctrl-C.
#
# First-time setup is handled automatically (venv + pip install, npm install).
#
# Cross-platform: works on macOS/Linux (bash) and Windows (Git Bash). It detects
# whether `python`/`python3` is available and whether the virtualenv puts its
# executables in `bin/` (Unix) or `Scripts/` (Windows).

set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- Pick a Python interpreter ---------------------------------------------
if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "[PulseCV] ERROR: Python not found. Install Python 3.10+ and ensure it's on PATH." >&2
  exit 1
fi

if ! command -v node >/dev/null 2>&1; then
  echo "[PulseCV] ERROR: Node.js not found. Install Node 18+ (https://nodejs.org)." >&2
  exit 1
fi

# --- Backend setup ---------------------------------------------------------
cd "$ROOT/backend"
if [ ! -d ".venv" ]; then
  echo "[PulseCV] Creating Python virtual environment…"
  "$PY" -m venv .venv
fi

# Virtualenv executables live in Scripts/ on Windows, bin/ on Unix.
if [ -d ".venv/Scripts" ]; then
  VENV_PY=".venv/Scripts/python"
else
  VENV_PY=".venv/bin/python"
fi

if [ ! -f ".venv/.installed" ]; then
  echo "[PulseCV] Installing backend dependencies (this may take a minute)…"
  "$VENV_PY" -m pip install --upgrade pip >/dev/null
  "$VENV_PY" -m pip install -r requirements.txt
  touch ".venv/.installed"
fi

# --- Frontend setup --------------------------------------------------------
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
  echo "[PulseCV] Installing frontend dependencies…"
  npm install
fi

# --- Launch both -----------------------------------------------------------
echo "[PulseCV] Starting backend on http://127.0.0.1:8000"
cd "$ROOT/backend"
"$VENV_PY" -m uvicorn main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

echo "[PulseCV] Starting frontend on http://127.0.0.1:5173"
cd "$ROOT/frontend"
npm run dev &
FRONTEND_PID=$!

cleanup() {
  echo ""
  echo "[PulseCV] Shutting down…"
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM

echo ""
echo "  PulseCV is running."
echo "  -> Open http://127.0.0.1:5173 in your browser and allow camera access."
echo "  Press Ctrl-C to stop."
echo ""
wait
