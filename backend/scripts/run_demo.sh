#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR/backend"

source .venv/bin/activate

# Start backend in background
uvicorn app:app --host 127.0.0.1 --port 8000 > /tmp/due_diligence_backend.log 2>&1 &
UVICORN_PID=$!

cleanup() {
  kill "$UVICORN_PID" >/dev/null 2>&1 || true
}
trap cleanup EXIT

# Run bootstrap (from repo root)
cd "$ROOT_DIR"
python3 backend/scripts/bootstrap_demo.py

echo ""
echo "Backend is running (PID=$UVICORN_PID)."
echo "Press Ctrl+C to stop."
wait "$UVICORN_PID"
