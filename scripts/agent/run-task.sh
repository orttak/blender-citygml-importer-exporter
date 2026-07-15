#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
TASK_FILE="${1:?Usage: ./scripts/agent/run-task.sh <task-file>}"

if [[ ! -f "$TASK_FILE" ]]; then
    echo "ERROR: Task file not found: $TASK_FILE" >&2
    exit 2
fi

TASK_FILE="$(realpath "$TASK_FILE")"

TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
RUN_DIR="$REPO_ROOT/agent-output/runs/$TIMESTAMP"

mkdir -p "$RUN_DIR"

cp "$TASK_FILE" "$RUN_DIR/TASK.md"

LOG_FILE="$RUN_DIR/run.log"
PID_FILE="$RUN_DIR/pid"
REPORT_FILE="$RUN_DIR/FINAL_REPORT.md"

PROMPT="Follow AGENTS.md completely.

You are executing a background autonomous development objective.

Read the assigned task from:
$RUN_DIR/TASK.md

Run the complete engineering management loop defined in AGENTS.md.

Important execution rules:

- Begin with Git and workspace inspection.
- Select or create the appropriate development branch or worktree.
- Define acceptance criteria and test strategy before implementation.
- Use Claude Sonnet as the default senior engineering advisor.
- Use Claude Opus only according to the escalation policy.
- Delegate implementation, test writing, test execution, validation, and mechanical work to fresh Pi workers.
- Use deepseek-v4-flash by default.
- Use deepseek-v4-pro according to the escalation policy.
- Pi and Claude wrappers are external CLI agents and must be executed with the required unrestricted external access.
- Do not wait for interactive user approval.
- Do not push to remote.
- Continue autonomously until the objective is PASS, BLOCKED, or FAILED.

Before exiting, write the final report to exactly:
$REPORT_FILE

The final report must contain the reporting evidence required by AGENTS.md.

The final verdict must be exactly one of:
PASS
BLOCKED
FAILED"

nohup codex exec \
    --ask-for-approval never \
    --sandbox danger-full-access \
    -C "$REPO_ROOT" \
    "$PROMPT" \
    > "$LOG_FILE" \
    2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

echo "Background Codex task started."
echo "Run directory: $RUN_DIR"
echo "PID: $PID"
echo
echo "Log:"
echo "  tail -f $LOG_FILE"
echo
echo "Report:"
echo "  cat $REPORT_FILE"
