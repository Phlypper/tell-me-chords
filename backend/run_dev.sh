#!/usr/bin/env bash
set -euo pipefail

MODEL="/Volumes/my-disk/models/llm/qwen2.5-3b-instruct-q4_k_m.gguf"
LLM_PORT="8080"
API_PORT="8000"

# If llama-server already running on that port, don't start another
if lsof -nP -iTCP:"$LLM_PORT" | grep -q LISTEN; then
  echo "llama-server already listening on port $LLM_PORT"
else
  echo "Starting llama-server on port $LLM_PORT..."
  # -ngl 999 = push layers to GPU (good on your M4 Max)
  llama-server -m "$MODEL" --port "$LLM_PORT" -ngl 999 > llm_server.log 2>&1 &
  LLM_PID=$!
  echo "llama-server pid: $LLM_PID"
fi

# Point backend at the LLM
export CHORD_LLM_BASE_URL="http://127.0.0.1:${LLM_PORT}/v1"
export CHORD_LLM_MODEL="qwen"
export CHORD_LLM_API_KEY=""
export CHORD_NORM_CACHE_TTL="86400"

echo "Starting FastAPI on port $API_PORT..."
uvicorn main:app --reload --port "$API_PORT"
