# Fix Bundled Python Dependencies (pyproj / lxml) — Development Plan

- **Created:** 2026-07-16
- **Author:** Claude (senior engineering advisor role, per `AGENTS.md`)
- **Status:** Proposed — not started
- **Goal:** Replace the hand-rolled `Python_Module` / `bundled_deps.py` sys.path shim with Blender's native per-platform wheel bundling (`blender_manifest.toml` → `wheels = [...]`), so `lxml`/`pyproj` load correctly on every OS the add-on claims to support, and CI actually catches it when they don't.

---

## 0. How to use this document

This is a **handoff plan** for the executing agent (Pi/DeepSeek per `AGENTS.md`), advised by Claude and judged by Codex. It grew out of a `/diagnosing-bugs` session (Section 2), not fresh interview — the root cause is already grounded with file:line citations. Do not re-open the diagnosis; execute Section 3.

---

## 1. Problem statement (from the user)

Export crashes at add-on load / export time with:

```
ModuleNotFoundError: No module named 'pyproj._context'
```

on a teammate's **Mac**, triggered from `io/gml3_writer.py` → `io/writer/exporter.py` → `io/writer/crs_transform.py` → `pyproj`. A second teammate on **Windows** gets a related but more severe failure: `pyproj` **cannot be found at all**. Both happen on ordinary exports, unrelated to the CityFurniture/Vegetation attribute fix (`8adb62c`) that was merged the day before — that fix touches `io/writer/exporter.py` and `io_v2/writer/exporter.py` but never the CRS/import chain, and the failing import (`crs_transform.py`) hasn't changed since the very first commit.

The user's underlying complaint, stated directly: **Blender should handle bundling/selecting the right native dependency for the current OS automatically once the add-on is enabled** — not via custom code the project maintains itself.

---

## 2. Grounded diagnosis (already established, with citations)

The add-on bundles `lxml` and `pyproj` itself, because Blender does not ship them. Today this is done via two competing, overlapping mechanisms, both broken:

1. **`Python_Module/`** — a directory committed once in the first commit (`12bbf85`, 2026-05-13) and never touched since (`git log -- Python_Module` shows exactly one commit). It contains **only `win_amd64` (`.pyd`) and `manylinux2014_x86_64` (`.so`) binaries** for `pyproj`/`lxml` — no macOS binaries exist in it at all (`find Python_Module -iname "*darwin*"` → empty), despite `dependencies.yaml:36-40` declaring `macosx_11_0_x86_64` and `macosx_11_0_arm64` as supported platforms and the README claiming macOS support.

2. **`python_deps/py<version>/site-packages`** — generated fresh per CI run by `scripts/fetch_deps.py`, driven by `dependencies.yaml`'s declared `versions: [3.11, 3.13, 3.14]` × `platforms: [win_amd64, manylinux2014_x86_64, macosx_11_0_x86_64, macosx_11_0_arm64]`.

Both are loaded at add-on start via `__init__.py:7-9` (`ensure_bundled_site_packages`), and both are broken independently:

- **`bundled_deps.py:14-23` (`_is_path_compatible`)** only recognizes the Windows-style `cpXXX` ABI tag via regex (`ABI_TAG_PATTERN = re.compile(r"cp(\d{2,3})")`). Linux/macOS extension filenames use `cpython-XXX-<platform>.so`, which this regex never matches — so a folder is never rejected for having the **wrong OS**, only for having the wrong CPython minor version. A folder with zero macOS binaries is confidently reported "compatible" on macOS.
- **`bundled_deps.py:50-61` (`ensure_bundled_site_packages`)** iterates candidate paths in the order `python_deps` → `Python_Module`, but does `sys.path.insert(0, path)` for each — so the **last one processed ends up first**. `Python_Module` (stale, Win/Linux-only) always shadows `python_deps` (fresh, meant to cover all four platforms), regardless of which one actually has the correct binary for the current machine.
- **`scripts/fetch_deps.py:416-458` (`fetch_python_modules`)** issues one `pip download` per module with **all four `--platform` flags at once**. If that call fails for any reason, the code silently retries **with no platform constraint at all** (`cmd_fallback`, line 446) — which resolves wheels for whatever OS the *CI runner* is (`image: python:3.11-slim`, i.e. Linux, per `.gitlab-ci.yml`). A degraded `python_deps` can end up Linux-only while still being treated as "the multi-platform build," and — combined with the shadowing bug above — can end up hiding a perfectly good platform-specific `Python_Module` binary on Windows, which plausibly explains the Windows symptom being *worse* (module missing entirely) rather than just missing the mac-only `_context` symbol.
- **CI never exercises this code at all.** `.gitlab-ci.yml:173-182` (`test:blender` job) explicitly `pip install`s `lxml`/`pyproj` straight into Blender's bundled Python and then `rm -rf`s **both** `Python_Module` **and** `python_deps` before running any add-on tests. Every green CI pipeline to date has tested with the bundling mechanism physically deleted. This is the real reason two independently broken bundling paths shipped to users unnoticed.
- **`blender_manifest.toml` was removed in `86b7a7a`** ("BugFix PluginName, Manifest entfernt", 2026-05-15) — but the diff shows this was purely a fix for an add-on **folder-name mismatch** (`citygml-importer-exporter` vs `citygml_importer_exporter`); the deleted manifest never declared `wheels = [...]` in the first place. There is **no prior evidence that native wheel bundling was tried and rejected** — the field is simply unused today.

**Verdict: structural, not a one-line fix.** The correct destination is Blender's native Extensions-platform wheel mechanism (`blender_manifest.toml` → `wheels = [...]`), which selects the right wheel for the running interpreter/OS itself and eliminates `bundled_deps.py`'s hand-rolled ABI/platform detection and its path-priority bug entirely. This also directly answers the user's question: yes, this is what Blender is *supposed* to do, and currently isn't being asked to.

---

## 3. The plan

### Phase 1 — Diagnosis (done)

Captured in full in Section 2 above, with file:line citations. No further investigation needed before starting Phase 2.

### Phase 2 — Migrate to native wheel bundling

**Skill:** `/to-tickets` → `/implement` (this is a multi-file, CI-touching change; split by the sub-steps below, each independently landable and testable).

1. **Reintroduce `blender_manifest.toml`** at repo root: `schema_version`, `id = "citygml_importer_exporter"`, `blender_version_min = "4.2.0"` (raised from the current `bl_info`'s `4.0.0` — Extensions/`wheels` require 4.2+; needs explicit sign-off, see Implementation Decisions), `[permissions]`, `[build] paths_exclude_pattern` (carry over the excludes from the deleted version plus current ones in `.gitlab-ci.yml`'s `EXCLUDES`), and a `wheels = [...]` array. Remove `bl_info` from `__init__.py` (Blender extensions do not use both).
2. **Rework `scripts/fetch_deps.py`** to download one intact `.whl` file per `(module, python version, platform)` combination into a `wheels/` directory (no extraction/merging into a shared `site-packages`), and to **fail the build loudly** if any declared combination can't be resolved — no silent no-platform fallback.
3. **Delete `bundled_deps.py` and `Python_Module/`**, and the `ensure_bundled_site_packages` call in `__init__.py`. Blender's own extension loader takes over entirely.
4. **Update `.gitlab-ci.yml`**: the `test:blender` job's `rm -rf Python_Module python_deps` step becomes moot once those are gone — replace the manual `pip install lxml pyproj` step with an actual install of the packaged extension (so CI exercises the real `wheels` mechanism, closing the blind spot from Section 2), or at minimum keep both a "real path" test and the fast pip-installed functional test side by side.
5. **Extend `scripts/tests/check_bundle_contents.py`** (existing seam, already used by `scripts/tests/unit/test_bundle_contents.py`) to assert every `wheels` entry in `blender_manifest.toml` exists inside the packaged zip, and that the set of wheel filenames covers every `(version, platform)` pair declared in `dependencies.yaml`. This is the regression test that would have caught both the missing-macOS-binaries case and a silent Linux-only fallback.
6. **Update `README.md`/`README_DE.md`** to drop `Python_Module`/`python_deps` references and describe the `wheels` mechanism instead.

---

## User Stories

1. As a Mac user of the add-on, I want CityGML export to load `pyproj` correctly, so that export doesn't crash with `ModuleNotFoundError: No module named 'pyproj._context'`.
2. As a Windows user of the add-on, I want `pyproj`/`lxml` to be found at all, so that export doesn't fail with a missing-module error.
3. As a Linux user of the add-on, I want the existing working behavior preserved, so that this migration doesn't regress the one platform that currently works.
4. As the add-on maintainer, I want Blender itself to select the correct native dependency for the running OS/Python version, so that I no longer maintain custom ABI/platform-detection code.
5. As the add-on maintainer, I want the CI pipeline to build the same artifact a user installs, so that a green pipeline is actually evidence the dependency-loading path works.
6. As the add-on maintainer, I want the packaging step to fail loudly if a declared platform's wheel can't be fetched, so that a degraded build never silently ships.
7. As a release engineer, I want a single automated check that the shipped zip's wheels cover every platform/version `dependencies.yaml` declares, so that platform-coverage gaps are caught before release, not after a user report.
8. As a developer reading `dependencies.yaml`, I want it to be the single source of truth for supported Python versions/platforms, with no separate hand-maintained binary folder that can drift out of sync with it.

---

## Implementation Decisions

- **Reinstate `blender_manifest.toml`**, using the schema from the deleted version (`86b7a7a^:blender_manifest.toml`) as the starting point, plus a new `wheels = [...]` array populated from the `fetch_deps.py` output.
- **Raise `blender_version_min` to `4.2.0`.** Needs explicit confirmation from the team — this drops support for any Blender 4.0/4.1 installs the legacy `bl_info` currently declares as minimum. Flag this loudly; do not assume silently.
- **Remove `bl_info` from `__init__.py`** entirely — Blender's extension system reads identity/version from the manifest, not from `bl_info`; keeping both risks Blender treating the add-on inconsistently between legacy and extension install paths.
- **`fetch_deps.py` fetches wheels, not extracted trees.** One `.whl` per `(module, python version, platform)` tuple, kept intact, referenced by relative path from `blender_manifest.toml`. No more flattening multiple platforms' compiled extensions into one shared directory (which is also what let a same-named macOS x86_64/arm64 `.so` silently overwrite the other when both were unpacked into the same folder — a second latent bug worth naming even though it wasn't this bug's direct cause).
- **No silent fallback on a failed platform-constrained download.** If `pip download --platform X ...` fails for a declared platform, the pipeline should fail the job, not quietly substitute the CI runner's own platform.
- **INTERN/EXTERN dual packaging is preserved as-is** — the `wheels` migration only changes how `lxml`/`pyproj` are bundled; it doesn't touch the `citydb-tool`/`vcdb-tool` split.
- **`Python_Module/` and `bundled_deps.py` are deleted outright**, not deprecated in place — once `wheels` covers `lxml`/`pyproj`, nothing reads them.

---

## Testing Decisions

- **Primary new seam:** `scripts/tests/check_bundle_contents.py`, exercised via the existing `scripts/tests/unit/test_bundle_contents.py` harness (loads the checker module with `importlib`, writes fixture zips, asserts on `main()`'s return code / printed errors — same pattern already used there). Add cases for: missing wheel referenced in the manifest, and a `dependencies.yaml` platform/version combination with no matching wheel file in the zip.
- **Secondary seam:** `scripts/fetch_deps.py`, via a `test_dependency_manifest.py`-style unit test (dynamic `importlib` load, same as the existing file) asserting that a simulated failed platform-constrained `pip download` raises/fails the build rather than falling back silently. Mock `subprocess.run`, don't hit the network.
- **CI-level regression:** the `test:blender` job should, at least once, install the packaged zip **as Blender would** (native extension install, or unzip + `--addons`) without pre-seeding `pip install lxml pyproj`, so the actual dependency-loading path is exercised the way a user experiences it. This is the test that would have caught the original bug and must not regress back into a blind spot.
- Good tests here assert **externally observable behavior** — "does `import pyproj` succeed inside the installed add-on's environment", "is the packaged zip's wheel set complete" — not the internals of `fetch_deps.py`'s HTTP calls.

---

## Out of Scope

- The CityFurniture/Vegetation attribute-export fix (`8adb62c` on `agent/citygml-multimodule-export`) — confirmed unrelated (Section 2), not touched by this plan.
- Any change to `citydb-tool`/`vcdb-tool` (Java tool) bundling or the INTERN/EXTERN split logic itself.
- Publishing to the official extensions.blender.org registry — this plan only covers side-loadable/manually-distributed zip installs via the manifest+wheels mechanism, which works without registry submission.
- Retroactively fixing already-distributed zips; this plan only covers the next release.

---

## Further Notes

- This repo's current branch is `agent-implementation`; the CityFurniture fix lives on `agent/citygml-multimodule-export`. Confirm which branch this plan should be based on before starting Phase 2, so the manifest/CI changes don't need to be re-applied across a merge.
- The biggest single lesson here (worth keeping even after the fix lands): **CI deleting the exact thing it should be testing** is why this shipped in the first place. Any future "bundle a native dependency" work should default to testing the real installed artifact, not a pip-installed stand-in.
