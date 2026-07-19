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
RUN_ROOT="$REPO_ROOT/agent-output/runs"
RUN_DIR="$RUN_ROOT/$TIMESTAMP"

mkdir -p "$RUN_DIR"

TASK_SNAPSHOT="$RUN_DIR/TASK.md"
LOG_FILE="$RUN_DIR/run.log"
PID_FILE="$RUN_DIR/pid"
EXIT_FILE="$RUN_DIR/exit-code"
RUN_REPORT_FILE="$RUN_DIR/RUN_REPORT.md"
NOTES_FILE="$RUN_DIR/NOTES.md"
REPORT_FILE="$RUN_DIR/FINAL_REPORT.md"

cp "$TASK_FILE" "$TASK_SNAPSHOT"

cat > "$RUN_REPORT_FILE" <<EOF
# Agent Run Report

- Repository: $REPO_ROOT
- Task snapshot: $TASK_SNAPSHOT
- Started at: $(date -Is)
- Run directory: $RUN_DIR
- Log file: $LOG_FILE
- Notes file: $NOTES_FILE
- Final report: $REPORT_FILE
- PID file: $PID_FILE
- Exit code file: $EXIT_FILE

## Status

- Started

## Important Notes

Codex may append important intermediate notes to NOTES.md during the run.
EOF

cat > "$NOTES_FILE" <<EOF
# Agent Run Notes

Codex may append important intermediate findings, risks, decisions, and status updates here during the run.
EOF

PROMPT="Follow AGENTS.md completely.

You are executing a background autonomous development objective.

The immutable task snapshot is located at:
$TASK_SNAPSHOT

Read it completely.

Run the complete engineering management loop defined in AGENTS.md.

Important:
- Begin with Git and workspace inspection.
- Codex owns branch and worktree decisions.
- Define acceptance criteria and test strategy.
- Use Claude Sonnet as the default senior engineering advisor.
- Use Claude Opus only according to AGENTS.md escalation policy.
- Delegate coding, tests, command execution, and validation work to fresh Pi workers.
- Use deepseek-v4-flash by default.
- Use deepseek-v4-pro according to AGENTS.md escalation policy.
- Claude and Pi wrappers are external CLI agents.
- Do not wait for interactive user approval.
- Do not push to remote.
- Continue until PASS, BLOCKED, or FAILED.

Runtime control files are in the repository's ignored agent-output run directory.

Do not delete, move, clean, or reset the run directory:
$RUN_DIR

Only write the requested run notes, final report, and task evidence there.

The default run report is located at:
$RUN_REPORT_FILE

When you discover important intermediate findings, risks, decisions, or status updates during the run, append concise notes to:
$NOTES_FILE

Before exiting, write the final report to exactly:
$REPORT_FILE

The final verdict must be exactly one of:
PASS
BLOCKED
FAILED"

(
    set +e
    codex \
        -a never \
        -s danger-full-access \
        exec \
        -C "$REPO_ROOT" \
        "$PROMPT"

    CODEX_EXIT=$?
    set -e
    echo "$CODEX_EXIT" > "$EXIT_FILE"
    exit "$CODEX_EXIT"
) > "$LOG_FILE" 2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

echo "Background Codex task started."
echo "Run directory: $RUN_DIR"
echo "PID: $PID"
echo
echo "Check status:"
echo "  ps -p $PID -o pid,etime,stat,cmd"
echo
echo "Watch log:"
echo "  tail -f $LOG_FILE"
echo
echo "Run report:"
echo "  cat $RUN_REPORT_FILE"
echo
echo "Run notes:"
echo "  tail -f $NOTES_FILE"
echo
echo "Final report:"
echo "  cat $REPORT_FILE"
echo
echo "Exit code:"
echo "  cat $EXIT_FILE"
