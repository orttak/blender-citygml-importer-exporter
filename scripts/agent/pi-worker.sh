#!/usr/bin/env bash
set -euo pipefail

MODEL="${1:-deepseek-v4-flash}"
PROMPT_INPUT="${2:?Prompt file path or prompt text required}"

if [[ -f "$PROMPT_INPUT" ]]; then
    PROMPT_ARG="@$PROMPT_INPUT"
    PROMPT_LABEL="$PROMPT_INPUT"
else
    PROMPT_ARG="$PROMPT_INPUT"
    PROMPT_LABEL="<inline>"
fi

echo "[pi-worker] starting fresh worker"
echo "[pi-worker] model=$MODEL"
echo "[pi-worker] prompt=$PROMPT_LABEL"

pi \
    --provider local-ds4 \
    --model "$MODEL" \
    --no-session \
    -p "$PROMPT_ARG"

EXIT_CODE=$?

echo "[pi-worker] worker exited with code=$EXIT_CODE"

exit "$EXIT_CODE"
