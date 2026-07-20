# 01 — Shared opening-ring validation helper

**Parent plan:** `docs/agent/export-error/opening-ring-degeneracy-findings.md`

**What to build:** A single shared function that decides whether a 3D point
loop (an opening's exterior boundary, or a wall polygon's interior hole ring)
is geometrically valid enough to use. It is the one place that answers "is
this ring degenerate?" — every other ticket in this plan (02, 03, 04) calls
it instead of reimplementing dedup/area logic. No behavior at any call site
changes yet; this ticket only introduces and tests the helper in isolation.

The findings doc identified two distinct degenerate shapes actually observed
in CityDoctor-flagged output, and the helper must catch both:

- **Pattern A** (too-few-points): a ring with only 2 unique vertices, written
  as `A → B → B → A`.
- **Pattern B** (consecutive-same): a ring with 4 correct unique corners, but
  the start vertex duplicated right after the ring begins:
  `P1 → P1 → P2 → P3 → P4 → P1(close)`.

Validation logic:

1. Drop consecutive duplicate points (matching the existing tolerance
   convention already used for this kind of check elsewhere in the codebase,
   e.g. `Openings_Cutter.py`'s `cleaned_polygon_points`, `tol=1e-6`).
2. Drop a duplicate closing point (last == first) if present, the same way
   `cleaned_polygon_points` does.
3. Require at least 3 distinct points after steps 1–2.
4. Compute the loop's planar area and require it above a small tolerance
   (catches collinear/zero-area loops that still have ≥3 distinct points).

Return both a boolean verdict and enough detail (e.g. distinct-point count,
computed area) that a caller can build a useful error message — callers in
tickets 02–04 need to report *why* a ring was rejected, not just that it was.

Place the helper somewhere all three consumer sites can import it without a
new circular dependency: `shared/facade_placement.py` (used by sites 2 and
4) and `shared/writer_geometry.py` (site 6) can both reach a new small
`shared/` module, or the function can live in `shared/writer_geometry.py`
itself if that avoids the extra module — pick whichever keeps the import
graph simplest, there's no existing precedent forcing one over the other.

**Blocked by:** None — can start immediately.

**Status:** done

**Resolved ambiguity (checked with user before implementing):** the
checklist below originally said Pattern B must be detected "as degenerate."
That contradicted the Validation-logic steps above (drop consecutive dups,
*then* check count/area) and the parent fix-plan's "sanitize, then only halt
if it still fails" design: Pattern B's raw consecutive-duplicate-at-start is
exactly what step 1 exists to clean up, and once cleaned it's a legitimate
4-point quad. Resolved as: **Pattern B validates as non-degenerate after
cleanup** — the helper's job is to collapse the consecutive duplicate and
correctly recognize the result as valid, not to reject any ring that ever
contained one. This is what `shared/writer_geometry.py`'s `validate_ring`
implements and what its tests assert.

- [x] Shared function exists in a module importable from both
      `shared/facade_placement.py` and `shared/writer_geometry.py` —
      implemented directly in `shared/writer_geometry.py` (already the
      single choke point both `io_v2/writer/geometry.py` and
      `io/writer/geometry.py` re-export from; `facade_placement.py` reaches
      it as a same-package sibling import, no new module needed)
- [x] Detects Pattern A (2 unique points, `A → B → B → A`) as degenerate
- [x] Detects Pattern B's cleanup path (4 unique points, duplicated start
      vertex `P1 → P1 → P2 → P3 → P4 → P1`) — collapses to a valid quad, per
      the resolved ambiguity above; regression-guarded by
      `test_pattern_b_collapses_before_count_check`, which asserts the
      *cleaned point list itself* has exactly 4 entries so the dedup step
      can't be skipped/faked
- [x] Accepts a valid non-degenerate quad/pentagon ring as valid
- [x] Rejects a collinear (zero-area) ring even when it has ≥3 distinct points
- [x] Unit tests (`scripts/tests/unit/test_writer_geometry_ring_validation.py`)
      cover all cases above
- [x] No existing call site is modified by this ticket — it only adds the
      helper and its tests
