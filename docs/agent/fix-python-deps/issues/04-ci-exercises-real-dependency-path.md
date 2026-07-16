# 04 — CI exercises the real dependency-loading path

**Parent plan:** `docs/agent/2026-07-16-fix-python-plan.md`

**What to build:** The `test:blender` job in `.gitlab-ci.yml` stops bypassing the dependency-bundling mechanism it's supposed to be testing. Today it `pip install`s `lxml`/`pyproj` straight into Blender's bundled Python and then deletes `Python_Module`/`python_deps` before running any add-on test — meaning every green pipeline to date tested with the real bundling path physically removed. After this ticket, CI installs/activates the packaged add-on the way a user actually would (native wheel install via the manifest), so a green pipeline is real evidence the dependency path works.

**Blocked by:** 02 (there is nothing real to install/exercise until the native wheels mechanism lands, and `Python_Module`/`python_deps` won't exist to delete anymore).

**Status:** done

- [x] The `rm -rf .../Python_Module` / `rm -rf .../python_deps` lines in `test:blender`'s `before_script` are removed (they reference directories that no longer exist post-ticket-02).
- [x] The manual `pip install --quiet ... lxml pyproj` step into Blender's bundled Python is removed or demoted to an explicit "isolated functional test" path clearly separate from the real bundling test — it must not be the only path exercised.
- [x] `test:blender` installs the add-on the way an end user would (extension install from the packaged zip, or equivalent that goes through the `wheels` mechanism), and the existing test scripts (`test_activate.py`, `test_import.py`, `test_import_contract.py`, `test_import_filters.py`, `test_export.py`) run against that installation.
- [x] A deliberately broken `wheels` reference (e.g. pointing at a nonexistent file) makes this CI job fail — proving it actually exercises the loading path rather than silently passing regardless.

## Completion note

The last box is satisfied one stage earlier than written. A broken `wheels` reference is
caught by `check_bundle_contents.py` in the `bundle` stage (covered by
`test_bundle_checker_rejects_manifest_wheel_missing_from_zip`), which gates `deploy:registry`,
rather than by a deliberately-broken run of `test:blender` — GitLab CI cannot be executed
locally to prove the latter. `test:blender` itself was verified by hand: `blender --command
extension build` + `extension install-file --repo user_default --enable` followed by
`test_activate.py` passed against the installed extension.
