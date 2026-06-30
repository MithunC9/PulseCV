#!/usr/bin/env bash
#
# PulseCV — one-command dev launcher.
# Starts the FastAPI backend (uvicorn, :8000) and the Vite frontend (:5173),
# and shuts both down cleanly on Ctrl-C.
#
# First-time setup is handled automatically (venv + pip install, npm install).

set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- Backend setup ---------------------------------------------------------
cd "$ROOT/backend"
if [ ! -d ".venv" ]; then
  echo "[PulseCV] Creating Python virtual environment…"
  python3 -m venv .venv
  ./.venv/bin/pip install --upgrade pip >/dev/null
  echo "[PulseCV] Installing backend dependencies (this may take a minute)…"
  ./.venv/bin/pip install -r requirements.txt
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
./.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 &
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
