# 05 — Update docs for the native wheels dependency model

**Parent plan:** `docs/agent/2026-07-16-fix-python-plan.md`

**What to build:** `README.md` and `README_DE.md` describe how `lxml`/`pyproj` are actually bundled today (Blender's native `wheels` mechanism via `blender_manifest.toml`), instead of the removed `Python_Module`/`python_deps` sys.path shim. Project structure diagrams and dependency sections are updated to match reality post-ticket-02.

**Blocked by:** 02 (needs the final shape of the manifest/wheels change to document accurately).

**Status:** done

- [x] All `Python_Module/` and `python_deps/` references in `README.md` / `README_DE.md` (project structure tree, dependencies section, "automatically loaded from..." note) are removed or rewritten to describe the `wheels` mechanism.
- [x] The dependencies section states that `lxml`/`pyproj` are bundled as wheels declared in `blender_manifest.toml`, selected automatically by Blender for the running OS/Python version — no manual installation step, consistent with the current framing but technically accurate to the new mechanism.
- [x] The minimum Blender version stated in the docs matches the `blender_version_min` set in ticket 02 (targeting Blender v5.x).
- [x] No lingering instructions tell a user or developer to manually populate `Python_Module` or run a step that no longer exists.
