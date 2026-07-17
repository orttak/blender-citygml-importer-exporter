# 13 — Round-trip matrix, final report, and flipping the default

**Ticket:** `docs/agent/semantic-hierarchy/issues/13-roundtrip-matrix-and-flag-default.md`
**Branch:** `agent/semantic-hierarchy-13-roundtrip-matrix` (based on ticket 12's `3d011cc`)
**Status:** Done. Matrix is green. `use_semantic_objects` default flipped to **ON**.

---

## Verdict

> Window, Door, Balcony and Chimney in both CityGML 2 and CityGML 3 files are
> represented in Blender as real, single, editable semantic objects, and
> schema-correct output with no duplicate geometry can be produced from that
> one common hierarchy.

**True**, with one narrow, pre-existing, documented exception: CityGML 2
export of a *multi-face* `BuildingInstallation` (e.g. a 6-face box Chimney)
writes one `bldg:lod2Geometry` per face instead of one `lod2Geometry`
wrapping a `MultiSurface` with several `surfaceMember`s, which trips real
XSD validation. This bug pre-dates this entire project (tickets 01-12) and
is present identically with `use_semantic_objects` **off** — it does not
block the flag flip. See §4.

## A note on "the task's twelve questions"

The ticket asks this report to answer "the task's twelve questions from the
task brief." That original task brief is not present anywhere in this
repository as a file — it was evidently given verbatim in an earlier
conversation and never committed. Rather than fabricate a plausible-looking
list, this report answers the seven questions the project's own committed
investigation document organized the work around
(`docs/agent/2026-07-16-semantic-hierarchy-investigation.md`, "Q1"-"Q7"),
plus everything ticket 13's own checklist asks for. See §6.

---

## 1. Round-trip matrix

Run via `scripts/headless/test_ticket13_roundtrip_matrix.py` against this
working copy (`BLENDER_USER_SCRIPTS` staged at `/tmp/cgml-probe-11`, symlinked
straight to this repo — see ticket 11/12's memory for the staging recipe).
Full machine-readable evidence: the script's JSON output (not committed;
reproduce with the command in the script's docstring).

| # | Row | CityGML 2 | CityGML 3 | Fixture |
|---|---|---|---|---|
| 1 | WallSurface | OK (9=9=9) | OK (9=9=9) | Railway LoD3 |
| 2 | Window | OK (15=15=15) | OK (15=15=15) | Railway LoD3 |
| 3 | Door | OK (6=6=6) | OK (6=6=6) | Railway LoD3 |
| 4 | WallSurface + multiple Windows | OK (5 walls qualify) | OK (5 walls qualify) | Railway LoD3 |
| 5 | WallSurface + Window + Door | OK (3 walls qualify) | OK (3 walls qualify) | Railway LoD3 |
| 6 | Balcony as BuildingInstallation | OK (name rung) | OK (name rung) | SemanticHierarchy_Installations |
| 7 | Chimney as BuildingInstallation | OK (2, name rung) | OK (2, name rung) | Railway LoD3 (real chimneys) |
| 8 | Balcony class/function | OK (class rung) | OK (class rung) | SemanticHierarchy_Installations |
| 9 | Chimney class/function | OK (function rung) | OK (function rung) | SemanticHierarchy_Installations |
| 10 | Window with source appearance | OK (X3DMaterial preserved) | OK (X3DMaterial preserved) | SemanticHierarchy_Appearance (new) |
| 11 | Balcony with source appearance | OK (X3DMaterial preserved) | OK (X3DMaterial preserved) | SemanticHierarchy_Appearance (new) |
| 12 | Opening interior ring | OK (41 rings present; no desync) | OK (41 rings present; no desync) | Railway LoD3 (exhaustive proof: ticket 09) |
| 13 | WallSurface under BuildingPart | OK (2 walls, correct parenting) | OK (2 walls, correct parenting) | BuildingParts (v3 twin authored this ticket) |
| 14 | Export after editing child geometry | OK (export byte-differs after edit) | OK (export byte-differs after edit) | Railway LoD3 (reuses ticket 07/11 pattern) |
| 15 | Legacy single-mesh export | OK (see §3) | OK (see §3) | Railway LoD3, flag OFF |

For every row: **input count == imported object count**, **parent
hierarchy correct** (openings parent to their WallSurface; installations
parent to the Building), **exported feature count matches input**,
**gml:id preserved at the feature level** (Building/WallSurface/Window/
Door/BuildingInstallation/BuildingPart — see §2 for what's *not*
preserved and why that's fine), and **round-trip re-import reproduces the
same counts**. Geometric validation (exact world-space vertex-coordinate
match between the original Window and the same Window after export +
re-import) was spot-checked and passed exactly (0 floating-point drift at
4-decimal rounding).

Schema validation ran via real `xmllint --schema` against the vendored
`Schema/citygml_2` / `Schema/citygml_3` XSDs (not the exporter's own
`xsd_validate` toggle, which — discovered while building this matrix — only
runs an internal semantic-rule checker, not real XSD compilation). Results:
7 of 8 exported files validate cleanly; the CityGML 2 Railway export fails
on the pre-existing multi-face-installation bug (§4).

## 2. What "gml:id preservation" does and doesn't mean here

Tickets 07/11 reconstruct exported geometry from each object's own Blender
mesh ("material-driven mesh reconstruction"), not by echoing the source
XML's geometry elements verbatim. That means `Polygon`/`LinearRing`/
`MultiSurface` container ids are freshly generated (`uuid4()`) on every
export — by design, not a bug (verified: even the pre-ticket-06 legacy
exporter does this; running the *same* code twice produces different
container ids). What must and does survive is **feature identity**:
`Building`, `WallSurface`, `Window`/`WindowSurface`, `Door`/`DoorSurface`,
`BuildingInstallation`, `BuildingPart` all keep their original `gml:id`
across export and re-import. The matrix's `gml_id_preservation` checks were
scoped to feature-level tags only, once this was confirmed.

## 3. Row 15 — legacy export is unchanged

"Byte-identical" can't mean a literal `diff -q`: the exporter's own
`uuid4()`-based geometry-container ids and a wall-clock `creationDate` make
even *the same unmodified code, run twice*, produce non-identical bytes
(verified directly: ran the pre-ticket-06 exporter twice on the same
fixture, diffed the two outputs — they differ in exactly the same way as
"pre-ticket-06 vs. current HEAD" differs).

Procedure: checked out a `git worktree` at `50689b8` (the last commit
before ticket 06, i.e. before any importer/exporter behaviour in this
project was touched), staged it as its own Blender add-on, and exported the
Railway v2/v3 fixtures with `use_semantic_objects=False`. Compared against
the same export from current HEAD, also with the flag off:

- Byte **length** identical: 182,801 bytes (v2), 189,526 bytes (v3), both
  runs.
- Textual diff after normalizing `gml:id` attributes, `#UUID_.../#ID_...`
  xlink targets, and `<creationDate>` text (the three non-deterministic
  fields): **exact match**, both schema versions.

Row 15 passes. The flag defaulting to OFF for five tickets (06-12) did its
job: the legacy path was never touched, and this is now measured evidence,
not inference. A reusable version of this check lives in
`scripts/headless/test_ticket13_legacy_byte_identical.py`.

## 4. One real bug found — not fixed, scope reasons

**CityGML 2 export of a multi-face `BuildingInstallation` produces one
`bldg:lod2Geometry` per face instead of one `lod2Geometry` containing a
`MultiSurface` with several `surfaceMember`s.** For the Railway fixture's
6-face box Chimneys this means 6 sibling `lod2Geometry` elements, which
violates the schema (`AbstractBuildingInstallationType`'s content model
allows the property once before moving on to `lod3Geometry`/
`lod4Geometry`/etc.) — confirmed by real `xmllint --schema` failure at
exactly those two elements.

**Confirmed pre-existing, not a regression:** reproduced identically with
`use_semantic_objects=False` (the untouched legacy path) on current HEAD.
This is the same class of finding as ticket 11's already-documented
"pre-existing v2 XSD infra bug" (`No matching global declaration available
for the validation root`, also reproduced again in this session's
regression sweep) — a longstanding defect in the CityGML 2 writer that
predates tickets 01-13 entirely. It was not caught by tickets 03/04's
Balcony/Chimney fixtures because those installations are single-quad (one
face), which degenerates the bug to a no-op.

**Not fixed here**, matching this project's established precedent (ticket
11 found and deliberately did not fix its own pre-existing v2 XSD gap):
fixing a legacy, flag-independent exporter defect is out of scope for a
round-trip-matrix-and-flag-flip ticket, and touching the shared v2
BuildingInstallation geometry-writing code this late risks the exact kind
of scope creep the project has consistently avoided. It affects CityGML 2
export of any multi-face installation (with or without this project's
semantic-object flag) and should be filed as its own ticket.

## 5. Performance vs. the flag-flip decision

Re-reviewed ticket 08's measurements (already committed, not re-run here):
100-building synthetic CityGML 3 fixture, `use_semantic_objects=True`:

| path | time | objects | polygons |
|---|---|---|---|
| non-streaming | 33.3s | 3,700 | 22,700 |
| streaming | 24.3s | 3,700 | 22,700 |

Marginal cost of the explode itself: ~25-28ms/building on top of either
import path, regardless of streaming. No pathological blow-up, no observed
regression in the geometry-instancing cache (ticket 08 found it wasn't
exercised either way, flag on or off, for this fixture shape). Nothing here
argues against flipping the default.

## 6. Answers to the investigation's Q1-Q7, reconfirmed

(`docs/agent/2026-07-16-semantic-hierarchy-investigation.md` — the
committed investigation this whole plan is built on. Restated briefly with
what's changed since.)

1. **Which XML elements become Blender objects (CityGML 3)?** Originally:
   only `Building`/`BuildingPart`/`Storey`/`BuildingRoom`/
   `BuildingInstallation`. Now, with the flag on (default): also
   `WallSurface`/`RoofSurface`/`GroundSurface`/`WindowSurface`/
   `DoorSurface`, each a real object, parented correctly.
2. **Objects/empties, or only material metadata?** Originally material
   metadata only. Now: real mesh objects, one per feature, geometry moved
   (never copied) out of the flat mesh.
3. **Where are parent-child relationships created?** Unchanged answer,
   extended: `semantic_explode.py` (tickets 06/10) now also parents
   surfaces to their Building/BuildingPart and openings to their
   WallSurface, reusing the same `cgml_parent_id` mechanism installations
   already used.
4. **How are WallSurface/Window/Door relationships represented?**
   Confirmed still true: `filling_parent_surface_id`/`opening_surface_id`
   material properties were sufficient — no new XML parsing was ever
   needed across tickets 06-13.
5. **Minimal safe patch?** The investigation recommended "Strategy A" (
   post-import hierarchy builder, geometry untouched) as the safe choice
   and flagged real mesh-splitting ("Strategy B") as riskier future work.
   Tickets 06/10 actually implemented Strategy B (real per-surface meshes,
   not empties) — safely, because ticket 07/11's export doesn't depend on
   `surface_id_map` for exploded objects (each object *is* one surface);
   it reconstructs geometry from the object graph instead. This ticket's
   matrix is the proof that choice was safe.
6. **Export risks?** All of README §3's contracts held for the whole
   matrix. The one unfiltered-mesh-collection risk called out in §3.1 was
   fixed in ticket 07/11 (`_is_semantic_hierarchy_geometry_object`) and
   the matrix's export-count-matches-input checks would have caught a
   regression.
7. **CityGML 2 comparison?** Ticket 10 brought CityGML 2 up to the same
   hierarchy CityGML 3 has (WallSurface objects, openings parented to
   their wall, not to the Building). Both schema versions now produce the
   *same* canonical object graph — proven again in this ticket's matrix
   (rows 1-14 pass identically for both versions) and previously in ticket
   12's cross-version export work.

## 7. The flag

`use_semantic_objects` defaults to **ON** as of this ticket
(`__init__.py`). The property description and the import panel's UI
warning ("Experimental - export cannot round-trip this model yet") were
updated/removed — that warning was accurate through ticket 06 and stale by
ticket 07; this ticket is what finally proves it wrong. Existing users who
depended on the flat-mesh import (flag off) can still get it by unchecking
the box; row 15 proves that path is bit-for-bit unchanged.

## 8. New fixtures authored this ticket

Following the project's established precedent (ticket 03 authored
Balcony/Chimney fixtures for a real coverage gap) — the corpus had **zero**
files anywhere with CityGML source appearance (`app:X3DMaterial`) and no
CityGML 3 twin of the `BuildingPart` inline-relation fixture:

- `test_files/Building/SemanticHierarchy_Appearance_LoD3_CityGML2.gml` /
  `..._CityGML3.gml` — one WallSurface+Window and one Balcony-class
  `BuildingInstallation`, each with a source `app:X3DMaterial`
  (`diffuseColor`) target. Schema-validated with `xmllint --schema` against
  a combined building+appearance+generics wrapper schema.
- `test_files/BuildingParts/BuildingParts_citygml3.gml` — CityGML 3 twin of
  the existing `BuildingParts_citygml2.gml` (a Building with its own
  WallSurface plus a `bldg:BuildingPart` with its own WallSurface).
  Schema-validated against `building.xsd`.

All four were validated with real `xmllint --schema` (not the addon's
internal semantic-rule checker), using a local XML catalog
(`/tmp/citygml-catalog.xml`) to redirect the OASIS xAL import to the
repo's bundled copy — the only network-dependent piece of the CityGML 2
schema chain in a sandboxed environment.

## 9. Regression sweep

Full pytest unit suite (94 tests, `cd scripts/tests/unit && python3 -m
pytest`) and every ticket 06-12 headless suite
(`test_ticket07_roundtrip/xsd/mixed_state`,
`test_ticket08_streaming_parity`, `test_ticket09_ring_opening_sync`,
`test_ticket10_v2_explode`, `test_ticket11_roundtrip/xsd/mixed_state/
v2_exporter`, `test_ticket12_cross_version`) re-run after flipping the
default and updating the UI — all still pass, unchanged from their
pre-ticket-13 behaviour.

## 10. Files changed

- `__init__.py` — `use_semantic_objects` default `False` → `True`;
  updated property description; removed the now-stale "experimental,
  can't round-trip" panel warning.
- `test_files/Building/SemanticHierarchy_Appearance_LoD3_CityGML{2,3}.gml`
  — new fixtures (§8).
- `test_files/BuildingParts/BuildingParts_citygml3.gml` — new fixture
  (§8).
- `scripts/headless/test_ticket13_roundtrip_matrix.py` — new, the matrix
  runner (§1).
- `scripts/headless/test_ticket13_legacy_byte_identical.py` — new, row 15
  helper (§3).
- `docs/agent/semantic-hierarchy/13-final-report.md` — this report.
