#!/usr/bin/env bash
set -euo pipefail

# When launched from the installed .app, the working dir is inside the .app bundle.
# We must point to the real project folders on disk.

PROJECT_ROOT="/Users/jasonwashburn/Desktop/my_ai_apps/tell-me-chords"
BACKEND_DIR="$PROJECT_ROOT/backend"

MODEL_PATH="/Volumes/my-disk/models/llm/qwen2.5-3b-instruct-q4_k_m.gguf"
LLM_PORT=8080
API_PORT=8000

# GUI apps often have a minimal PATH; make sure Homebrew + system tools are available.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

# Start llama-server if not already running
if ! lsof -nP -iTCP:$LLM_PORT | grep -q LISTEN; then
  echo "[start_services] starting llama-server on $LLM_PORT"
  llama-server -m "$MODEL_PATH" --port "$LLM_PORT" -ngl 999 > "$PROJECT_ROOT/llm_server.log" 2>&1 &
fi

# Start backend if not already running
if ! lsof -nP -iTCP:$API_PORT | grep -q LISTEN; then
  echo "[start_services] starting backend on $API_PORT"

  cd "$BACKEND_DIR"

  # Activate your backend venv
  # (must exist at: /Users/jasonwashburn/Desktop/my_ai_apps/tell-me-chords/backend/chords)
  # shellcheck disable=SC1091
  source chords/bin/activate

  export CHORD_LLM_BASE_URL="http://127.0.0.1:${LLM_PORT}/v1"
  export CHORD_LLM_MODEL="qwen"
  export CHORD_LLM_API_KEY=""
  export CHORD_NORM_CACHE_TTL="86400"

  uvicorn main:app --host 127.0.0.1 --port "$API_PORT" > "$PROJECT_ROOT/backend.log" 2>&1 &
fi

echo "[start_services] ok"