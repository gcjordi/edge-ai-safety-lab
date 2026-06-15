#!/usr/bin/env bash
# =============================================================================
# run_local.sh - start the model server and/or the audit app locally.
#
#   ./scripts/run_local.sh server   # start ONLY the llama.cpp model server
#   ./scripts/run_local.sh app      # start ONLY the Flask audit dashboard
#   ./scripts/run_local.sh both     # start the model server, then the app
#
# On the UNO Q under App Lab you normally just press "Launch" (App Lab runs
# python/main.py for you); use this script for the model server and for local
# off-board testing on your laptop.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODELS_DIR="${MODELS_DIR:-$HOME/safety-lab-models}"
MODEL_PATH="${MODEL_PATH:-$MODELS_DIR/qwen2.5-1.5b-instruct-q4_k_m.gguf}"
LLAMA_PORT="${LLAMA_PORT:-8080}"
CTX="${CTX:-2048}"
THREADS="${THREADS:-4}"   # QRB2210 has 4 cores

start_server() {
  echo ">> Starting model server on :$LLAMA_PORT  (model: $MODEL_PATH)"
  exec python3 -m llama_cpp.server \
    --model "$MODEL_PATH" \
    --host 127.0.0.1 --port "$LLAMA_PORT" \
    --n_ctx "$CTX" --n_threads "$THREADS"
}

start_app() {
  echo ">> Starting audit dashboard on :7000"
  cd "$ROOT/python"
  exec python3 main.py
}

case "${1:-both}" in
  server) start_server ;;
  app)    start_app ;;
  both)
    ( MODEL_PATH="$MODEL_PATH" start_server ) &
    sleep 4
    start_app
    ;;
  *) echo "usage: $0 {server|app|both}"; exit 1 ;;
esac
