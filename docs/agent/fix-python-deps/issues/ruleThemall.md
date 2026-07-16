# Run Task: Finish Python Dependency Wheel Follow-Ups 03, 04, 05

You are Codex running headless through `scripts/agent/run-task.sh`.

Follow `AGENTS.md` completely. Treat this file as the immutable task snapshot for the run.

## Starting Context

Ticket 02 is already complete and committed:

- Commit: `5a72cd6`
- Branch: `agent/native-wheel-bundling`
- Commit summary: native wheel bundling for `lxml` / `pyproj`

Important: ticket 02 required three extra supporting changes that were not explicitly in its original checklist:

- `dependencies.yaml` platform matrix was updated because `pyproj` did not resolve for every previously declared wheel target.
- CI build job artifacts were updated because the `wheels/` bundle was not reaching downstream jobs.
- `scripts/version_bump.py` was updated because it broke after `bl_info` was removed.

Do not undo, revert, or second-guess those ticket-02 support changes unless direct repository evidence proves they are broken and the fix is strictly required for tickets 03, 04, or 05.

Tickets 03, 04, and 05 have not been intentionally implemented yet.

## Required Branch Strategy

Before implementation, inspect Git state exactly as required by `AGENTS.md`.

Then create and work on a new dedicated branch based on the current ticket-02 result. Use this branch name unless it already exists:

```bash
agent/native-wheel-followups-03-05
```

If that branch already exists, inspect it and decide whether it is safe to continue. Do not overwrite or delete it. If a different branch name is required to avoid conflicting with existing work, choose a clearly related branch name and record the reason in the final report.

Do not push to any remote.

## Destructive Action Policy

Do not delete source files, directories, branches, commits, run directories, or user changes.

Do not run:

```bash
git reset --hard
git clean
git checkout -- <path>
git restore <path>
rm -rf
```

unless the task explicitly requires that exact deletion and repository evidence proves it is safe. For this task, no deletion is expected. Prefer editing, adding tests, and updating documentation.

If you encounter unrelated dirty working tree changes, preserve them. Do not include unrelated changes in your implementation. Use branch/worktree judgment per `AGENTS.md`, but do not discard user work.

## Scope

Complete the following tickets in order:

1. `docs/agent/fix-python-deps/issues/03-validate-wheel-platform-coverage.md`
2. `docs/agent/fix-python-deps/issues/04-ci-exercises-real-dependency-path.md`
3. `docs/agent/fix-python-deps/issues/05-update-docs-for-wheels-model.md`

You must complete them sequentially. Do not start implementation for 04 until 03 has been implemented and its focused tests have passed or you have documented a concrete blocker. Do not start 05 until 04 has been implemented and validated or you have documented a concrete blocker.

Do not modify tickets 01 or 02 except for reading them as context.

Do not implement unrelated feature work.

## Source Of Truth

Use the post-ticket-02 repository state as the source of truth, especially:

- `blender_manifest.toml`
- `dependencies.yaml`
- `.gitlab-ci.yml`
- `scripts/fetch_deps.py`
- `scripts/tests/check_bundle_contents.py`
- `scripts/tests/unit/test_bundle_contents.py`
- `scripts/version_bump.py`
- `README.md`
- `README_DE.md`

The parent plan is useful context, but if it conflicts with the actual ticket-02 implementation, the actual repository state wins.

In particular, for documentation updates, the minimum Blender version must match the `blender_version_min` currently declared in `blender_manifest.toml`. Do not use an older assumption from the planning document if ticket 02 chose a different value.

## Ticket 03 Acceptance Criteria

Implement validation for wheel/platform coverage in packaged bundles.

Required behavior:

- `scripts/tests/check_bundle_contents.py` reads the `wheels` array from `blender_manifest.toml`.
- It also reads the supported Python version and platform matrix from `dependencies.yaml`.
- Validation fails with a non-zero exit code and a clear message if any `wheels` entry in the manifest points to a file that is not actually present inside the packaged zip.
- Validation fails with a non-zero exit code and a clear message naming the missing Python/platform combination if the zip does not contain wheel files covering every declared `(python version, platform)` combination.
- A complete bundle passes.
- The existing CI bundle stage must continue to invoke this checker so an incomplete bundle fails before deploy/registry work.

Required tests:

- Extend `scripts/tests/unit/test_bundle_contents.py` with fixture-based tests for:
  - a zip missing one platform wheel, expected to fail and name the missing platform;
  - a manifest `wheels` entry with no matching file in the zip, expected to fail;
  - a fully correct bundle, expected to pass.

## Ticket 04 Acceptance Criteria

Make CI exercise the real native-wheel dependency-loading path.

Required behavior:

- In `.gitlab-ci.yml`, remove obsolete `test:blender` cleanup of `Python_Module` and `python_deps` paths if still present.
- Remove the manual `pip install lxml pyproj` shortcut from the main real-path `test:blender` flow, or clearly isolate it as a separate functional fallback that is not the only path tested.
- Ensure `test:blender` installs or activates the packaged add-on in the same way an end user would, so Blender's native manifest `wheels` mechanism is exercised.
- The existing Blender test scripts must still run against that installation:
  - `test_activate.py`
  - `test_import.py`
  - `test_import_contract.py`
  - `test_import_filters.py`
  - `test_export.py`
- Add or preserve evidence that a broken wheel reference would fail the CI path instead of silently passing. Prefer a focused script/unit validation if full CI cannot be run locally.

Do not invent a fragile CI flow. Inspect the existing pipeline and artifacts first, then make the smallest reliable update that proves the packaged zip and `wheels` mechanism are actually used.

## Ticket 05 Acceptance Criteria

Update documentation for the native wheels dependency model.

Required behavior:

- Update `README.md` and `README_DE.md`.
- Remove or rewrite all references to the old `Python_Module/` and `python_deps/` dependency loading model.
- Explain that `lxml` and `pyproj` are bundled as wheel files declared in `blender_manifest.toml`.
- Explain that Blender selects the compatible wheel automatically for the running OS and Python version through the native extensions mechanism.
- State that normal users should not manually populate dependency folders or manually install `lxml` / `pyproj`.
- Ensure the documented minimum Blender version matches `blender_manifest.toml`.
- Do not leave stale instructions that refer to removed dependency folders or the old sys.path shim.

## Claude Advisor Requirements

Use Claude Sonnet as the default senior engineering advisor for this run.

At minimum, consult Claude Sonnet:

1. Before implementation, after inspecting the relevant files, to challenge the acceptance criteria and test strategy for tickets 03, 04, and 05.
2. After implementation, to review the final diff for regression risk, especially CI behavior and whether tests actually prove the native wheel path.

Use Claude Opus only if Sonnet leaves a material architecture or CI uncertainty unresolved, or if implementation hits an intrinsically complex blocker that cannot be decomposed safely.

Every Claude invocation must be through `scripts/agent/claude-advisor.sh`.

For each Claude invocation, capture in the final report:

- model requested (`sonnet` or `opus`);
- purpose of consultation;
- exact command or wrapper used;
- whether it completed successfully;
- key advice accepted;
- key advice rejected and why;
- usage/cost/token data if exposed by the Claude CLI output.

If the current wrapper does not expose usage, still record the invocation count and wall-clock duration from logs where available. Do not fake token counts.

## Pi Worker Requirements

Use Pi workers for implementation, focused tests, and validation as required by `AGENTS.md`.

Use `deepseek-v4-flash` by default.

Use `deepseek-v4-pro` only for a bounded task that is too coupled or difficult for Flash, or after a focused Flash attempt fails with useful evidence.

Every Pi invocation must be through `scripts/agent/pi-worker.sh`.

For each Pi invocation, capture in the final report:

- model requested (`deepseek-v4-flash` or `deepseek-v4-pro`);
- purpose of the worker task;
- exact wrapper command;
- whether it completed successfully;
- files it changed or validation it performed;
- usage/token data if exposed by Pi output.

If Pi is backed by a local provider/Qwen/DeepSeek mapping, do not guess the hidden backend. Report the requested Pi model and provider evidence from the wrapper/log output.

## Usage And Agent Accounting

This run must explicitly report agent usage.

Write a final `FINAL_REPORT.md` in the run directory, and also write or update `agent-output/NIGHT_REPORT.md` as required by `AGENTS.md`.

Include a dedicated section titled:

```markdown
## Agent Usage Accounting
```

That section must include:

- Codex headless run start/end time and approximate wall-clock duration.
- Number of Claude Sonnet invocations.
- Number of Claude Opus invocations.
- Number of Pi Flash invocations.
- Number of Pi Pro invocations.
- Any token/cost/usage fields exposed by Codex/Claude/Pi CLI logs.
- A clear statement if exact token usage was not available from a CLI.
- The log lines or file locations used as evidence, such as `run.log`, worker stdout, or wrapper output.

Do not claim exact usage unless it is present in the logs or CLI JSON output.

## Validation Expectations

Run focused tests after each ticket where practical, and run the relevant broader validation before declaring PASS.

Expected validation likely includes:

- Unit tests covering `scripts/tests/check_bundle_contents.py`.
- Any existing packaging/bundle validation tests related to `blender_manifest.toml`, `dependencies.yaml`, or CI packaging.
- Static checks or script dry-runs that can validate the `.gitlab-ci.yml` path without needing full GitLab execution.
- Documentation grep checks proving old `Python_Module` / `python_deps` user-facing references are gone from README files.

If Blender is required for a validation and local Blender is available, use the repository's established Blender/headless test commands. The local system is expected to have Blender on PATH.

If full CI cannot be run locally, state that clearly and provide the strongest local evidence available.

## Final Report Requirements

Before exiting, write the final report exactly where `run-task.sh` asks for it.

The final report must include:

- assigned objective;
- starting branch and commit;
- branch created/used for this task;
- git state summary before and after;
- repository findings;
- acceptance criteria for 03, 04, 05;
- Claude Sonnet consultations;
- Claude Opus escalations, if any;
- Pi Flash delegations;
- Pi Pro escalations, if any;
- micro-task sequence;
- changed files;
- per-file completion notes for every changed file;
- test commands executed;
- test results and exit codes;
- usage/accounting section described above;
- unresolved risks;
- final verdict exactly one of:
  - `PASS`
  - `BLOCKED`
  - `FAILED`

Only use `PASS` if tickets 03, 04, and 05 are implemented and validated with repository evidence.

Use `BLOCKED` if an external limitation prevents completion despite correct effort.

Use `FAILED` if implementation was attempted but acceptance evidence is not satisfied.
