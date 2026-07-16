# 02 — Bundle lxml/pyproj via Blender's native wheels mechanism

**Parent plan:** `docs/agent/2026-07-16-fix-python-plan.md`

**What to build:** The add-on stops hand-rolling ABI/platform detection and sys.path shimming for `lxml`/`pyproj`. `blender_manifest.toml` is reintroduced with a `wheels = [...]` array pointing at the wheels produced by ticket 01, `bl_info` is removed from `__init__.py` (extensions use the manifest for identity/version, not `bl_info`), and `bundled_deps.py` + `Python_Module/` + the `ensure_bundled_site_packages()` call are deleted outright. When Blender installs/enables the packaged add-on, it selects and loads the correct `lxml`/`pyproj` wheel for the running OS/Python version itself.

**Blocked by:** 01 (needs real per-platform wheel files to reference and test against).

**Status:** ready-for-agent

- [ ] `blender_manifest.toml` exists at repo root with `schema_version`, `id = "citygml_importer_exporter"`, `wheels = [...]` referencing the wheels from ticket 01, and carries over `[permissions]` / `[build] paths_exclude_pattern` from the previously-deleted version (`86b7a7a^:blender_manifest.toml`) plus current CI excludes.
- [ ] Target Blender version is v5.x (per the team: v4 support is not a current goal) — set `blender_version_min` accordingly and do not add compatibility handling for Blender 4.x.
- [ ] `bl_info` is removed from `__init__.py`; the add-on relies solely on the manifest for identity/version metadata.
- [ ] `bundled_deps.py`, `Python_Module/`, and the `ensure_bundled_site_packages(...)` call in `__init__.py` are deleted.
- [ ] Installing the packaged add-on into a real Blender 5.x instance and running `import pyproj` / `import lxml` from within the add-on's environment succeeds with no custom sys.path code involved — this is the concrete fix for both the original Mac `ModuleNotFoundError: No module named 'pyproj._context'` and the Windows "pyproj not found at all" symptoms.
- [ ] Existing Blender-driven tests (`scripts/tests/test_activate.py`, `test_import.py`, `test_export.py`, etc.) still pass when run against an add-on installed this way.
