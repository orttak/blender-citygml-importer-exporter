#!/usr/bin/env bash
set -euo pipefail

MODEL="${1:-sonnet}"
PROMPT_INPUT="${2:?Prompt file path or prompt text required}"

if [[ -f "$PROMPT_INPUT" ]]; then
    PROMPT="$(cat "$PROMPT_INPUT")"
    PROMPT_LABEL="$PROMPT_INPUT"
else
    PROMPT="$PROMPT_INPUT"
    PROMPT_LABEL="<inline>"
fi

case "$MODEL" in
    sonnet|opus)
        ;;
    *)
        echo "ERROR: Unsupported Claude model: $MODEL" >&2
        echo "Allowed models: sonnet, opus" >&2
        exit 2
        ;;
esac

echo "[claude-advisor] starting fresh advisor"
echo "[claude-advisor] model=$MODEL"
echo "[claude-advisor] prompt=$PROMPT_LABEL"

claude \
    --model "$MODEL" \
    --dangerously-skip-permissions \
    -p "$PROMPT"

EXIT_CODE=$?

echo "[claude-advisor] advisor exited with code=$EXIT_CODE"

exit "$EXIT_CODE"
