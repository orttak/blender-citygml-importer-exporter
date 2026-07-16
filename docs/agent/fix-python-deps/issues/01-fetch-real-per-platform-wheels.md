# 01 — Fetch real, intact per-platform wheels

**Parent plan:** `docs/agent/2026-07-16-fix-python-plan.md`

**What to build:** `scripts/fetch_deps.py` downloads one intact `.whl` file per `(python module, python version, platform)` combination declared in `dependencies.yaml`, into a `wheels/` output directory — not extracted/merged into a shared `site-packages` tree. If a platform-constrained download fails for any declared combination, the script fails the build loudly instead of silently retrying without a platform constraint.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] `fetch_python_modules` (or its replacement) writes one untouched `.whl` file per `(module, version, platform)` tuple from `dependencies.yaml` into a `wheels/` directory — no `zipfile.extractall` merging of multiple platforms into one folder.
- [ ] The existing "no-platform-constraint fallback" retry path is removed. A failed platform-constrained `pip download` for a declared combination fails the script (non-zero exit), with an error naming the missing `(module, version, platform)`.
- [ ] A unit test (in the style of `scripts/tests/unit/test_dependency_manifest.py`, dynamically loading `fetch_deps.py` via `importlib`) mocks a failing `subprocess.run` for one platform and asserts the script raises/exits non-zero rather than falling back and succeeding silently.
- [ ] A unit test confirms that for a successful run, the output directory contains exactly one wheel file per declared `(module, version, platform)` combination — no fewer, no duplicated/overwritten filenames across platforms (e.g. the current macOS x86_64 vs arm64 same-filename collision does not occur, since wheels are no longer extracted into a shared directory).
- [ ] Running `python scripts/fetch_deps.py --python-only` locally (or against a test manifest fixture) produces the expected file layout, verified manually or via an integration-style test.
