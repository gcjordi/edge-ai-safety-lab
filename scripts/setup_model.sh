#!/usr/bin/env bash
# =============================================================================
# setup_model.sh - prepare the Device-Under-Test model on the Arduino UNO Q.
#
# Downloads a small quantized GGUF model and makes sure llama-cpp-python's
# OpenAI-compatible server is installed. Run ONCE on the board.
#
# Usage:
#   ./scripts/setup_model.sh                # default: Qwen2.5-1.5B (1.12 GB)
#   MODEL=small ./scripts/setup_model.sh    # lighter:  Qwen2.5-0.5B (491 MB)
# =============================================================================
set -euo pipefail

MODELS_DIR="${MODELS_DIR:-$HOME/safety-lab-models}"
MODEL="${MODEL:-default}"

if [ "$MODEL" = "small" ]; then
  REPO="Qwen/Qwen2.5-0.5B-Instruct-GGUF"
  FILE="qwen2.5-0.5b-instruct-q4_k_m.gguf"
else
  REPO="Qwen/Qwen2.5-1.5B-Instruct-GGUF"
  FILE="qwen2.5-1.5b-instruct-q4_k_m.gguf"
fi

echo ">> Edge AI Safety Lab :: model setup"
echo "   model repo : $REPO"
echo "   model file : $FILE"
echo "   target dir : $MODELS_DIR"
mkdir -p "$MODELS_DIR"

# 1) Ensure the server runtime is present (CPU build).
echo ">> Installing llama-cpp-python[server] (CPU)…"
pip install --break-system-packages --upgrade "llama-cpp-python[server]>=0.2.90"

# 2) Download the GGUF (prefer huggingface_hub, fall back to curl).
TARGET="$MODELS_DIR/$FILE"
if [ -f "$TARGET" ]; then
  echo ">> Model already present, skipping download."
else
  if command -v huggingface-cli >/dev/null 2>&1; then
    echo ">> Downloading via huggingface-cli…"
    huggingface-cli download "$REPO" "$FILE" --local-dir "$MODELS_DIR" --local-dir-use-symlinks False
  else
    echo ">> Downloading via curl…"
    curl -L --fail -o "$TARGET" \
      "https://huggingface.co/${REPO}/resolve/main/${FILE}?download=true"
  fi
fi

echo ""
echo ">> Done. Model ready at: $TARGET"
echo ">> Start the model server with:"
echo "     MODEL_PATH=\"$TARGET\" ./scripts/run_local.sh server"
