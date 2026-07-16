# 03 — Validate wheel/platform coverage in packaged bundles

**Parent plan:** `docs/agent/2026-07-16-fix-python-plan.md`

**What to build:** `scripts/tests/check_bundle_contents.py` (already run in the CI `bundle` stage, already covered by `scripts/tests/unit/test_bundle_contents.py`) is extended to assert that every `wheels` entry declared in `blender_manifest.toml` actually exists inside the packaged zip, and that the set of bundled wheel filenames covers every `(python version, platform)` pair declared in `dependencies.yaml`. This is the regression check that would have caught both "no macOS binaries at all" and "silently fetched Linux-only wheels for every platform."

**Blocked by:** 02 (needs the manifest's `wheels` field to exist and have a settled shape to validate against).

**Status:** done

- [x] `check_bundle_contents.py` reads `blender_manifest.toml`'s `wheels` array and `dependencies.yaml`'s `python.versions` × `python.platforms` matrix, and fails validation (non-zero exit, clear message naming the missing combination) if any declared `(version, platform)` pair has no corresponding wheel filename in the zip.
- [x] Validation also fails if a `wheels` entry in the manifest points at a file not actually present in the zip.
- [x] `scripts/tests/unit/test_bundle_contents.py` gains fixture-based cases: (a) a zip missing one platform's wheel → validation fails with a message naming that platform; (b) a manifest `wheels` entry with no matching file in the zip → validation fails; (c) a fully correct bundle → validation passes.
- [x] The CI `bundle` stage (already invoking `check_bundle_contents.py`) fails the pipeline on an incomplete bundle, before it ever reaches `deploy:registry`.

## Completion note

Coverage is decided by wheel-tag compatibility, not by string-matching the declared
platform: a wheel's filename deliberately does not echo the platform requested for it
(`--platform macosx_14_0_arm64` resolves to a `macosx_10_9_universal2` wheel), so an
equality check would reject the correct bundle. `_platform_tag_satisfies` therefore
models the parts that decide coverage — OS, architecture (universal2 provides arm64),
and the OS/glibc version floor, including compressed tag sets and legacy
`manylinux1/2010/2014` aliases.

Deliberately out of scope, because pip already guarantees them at fetch time and
re-deriving them invites false failures: `abi3` forward-compatibility, musllinux, and
package-level resolution. A wheel using those tags is treated as covering only its exact
declared platform string.
