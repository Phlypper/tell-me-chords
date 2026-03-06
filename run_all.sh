#!/usr/bin/env bash
set -euo pipefail

# -----------------------------
# CONFIG
# -----------------------------

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

MODEL_PATH="/Volumes/my-disk/models/llm/qwen2.5-3b-instruct-q4_k_m.gguf"

LLM_PORT=8080
API_PORT=8000
FRONTEND_PORT=5173

# -----------------------------
# Cleanup handler
# -----------------------------

cleanup() {
  echo ""
  echo "Shutting down services..."

  if [[ -n "${LLM_PID:-}" ]]; then
    kill "$LLM_PID" 2>/dev/null || true
  fi

  if [[ -n "${API_PID:-}" ]]; then
    kill "$API_PID" 2>/dev/null || true
  fi

  if [[ -n "${FRONTEND_PID:-}" ]]; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi

  exit 0
}

trap cleanup INT TERM

# -----------------------------
# Start LLM server
# -----------------------------

if lsof -nP -iTCP:$LLM_PORT | grep -q LISTEN; then
  echo "llama-server already running on port $LLM_PORT"
else
  echo "Starting llama-server..."
  llama-server \
    -m "$MODEL_PATH" \
    --port "$LLM_PORT" \
    -ngl 999 \
    > "$ROOT_DIR/llm_server.log" 2>&1 &
  LLM_PID=$!
  echo "llama-server PID: $LLM_PID"
  sleep 3
fi

# -----------------------------
# Export env for backend
# -----------------------------

export CHORD_LLM_BASE_URL="http://127.0.0.1:${LLM_PORT}/v1"
export CHORD_LLM_MODEL="qwen"
export CHORD_LLM_API_KEY=""
export CHORD_NORM_CACHE_TTL="86400"

# -----------------------------
# Start Backend
# -----------------------------

echo "Starting FastAPI backend..."
cd "$BACKEND_DIR"

# Activate virtualenv
source chords/bin/activate

uvicorn main:app --reload --port "$API_PORT" &
API_PID=$!
echo "Backend PID: $API_PID"

sleep 2

# -----------------------------
# Start Frontend
# -----------------------------

echo "Starting Vite frontend..."
cd "$FRONTEND_DIR"

npm run dev -- --port "$FRONTEND_PORT" &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"

echo ""
echo "---------------------------------------"
echo "tell-me-chords is running:"
echo "LLM:       http://127.0.0.1:${LLM_PORT}"
echo "Backend:   http://127.0.0.1:${API_PORT}"
echo "Frontend:  http://localhost:${FRONTEND_PORT}"
echo "---------------------------------------"
echo "Press Ctrl+C to stop everything."
echo ""

wait

