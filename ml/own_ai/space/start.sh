#!/bin/sh
# Download the model (private repo, Space secret HF_TOKEN), then serve the OpenAI-compatible API on :7860.
# --api-key: every /v1 call needs "Authorization: Bearer $OWN_AI_KEY" (/health stays open for wake-up checks).
# No --verbose: llama-server then logs timings and status only, never prompts or replies.
set -e
M=/tmp/model.gguf
if [ ! -s "$M" ]; then
  curl -sfL -H "Authorization: Bearer $HF_TOKEN" -o "$M" \
    "https://huggingface.co/$MODEL_REPO/resolve/main/$MODEL_FILE"
fi
exec /app/llama-server -m "$M" --jinja -t 2 -c 4096 -np 1 --host 0.0.0.0 --port 7860 \
  --api-key "$OWN_AI_KEY" --alias bb-advisor --no-webui
