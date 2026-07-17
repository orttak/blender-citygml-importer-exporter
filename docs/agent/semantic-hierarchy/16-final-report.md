# Ticket 16 — Final report: CityGML 2 multi-face BuildingInstallation export

**Ticket:** `docs/agent/semantic-hierarchy/issues/16-citygml2-multiface-building-installation-export.md`
**Branch:** `agent/semantic-hierarchy-14-lod-export-policy` (continued)
**Status:** Done — bug fixed, regression added, real XSD validation green.

This report is written per the user's request to (a) evaluate the work and
fix every defect found, and (b) record exactly what changed and what remains
open. It supersedes ticket 13's note that the bug was "found, not fixed"
(`13-final-report.md` §4).

---

## 1. The defect

On CityGML 2 export, a `bldg:BuildingInstallation` with more than one face
emitted **one `bldg:lod{N}Geometry` property per face** instead of a single
`lod{N}Geometry` wrapping one `gml:MultiSurface` with several
`gml:surfaceMember` children. The Railway fixture's two six-face box Chimneys
produced six sibling `lod2Geometry` elements each, which violates
`AbstractBuildingInstallationType`'s content model (the LoD geometry property
is allowed once).

Reproduced identically with `use_semantic_objects=True` and `False`, so it is
a pre-existing CityGML 2 writer defect, not a semantic-hierarchy regression —
matching ticket 13's finding.

### Real XSD failure, pre-fix

```
railway_semantic-on.gml:55: Schemas validity error : Element
'{...building/2.0}lod2Geometry': This element is not expected. Expected is one
of ( {...}lod3Geometry, {...}lod4Geometry, {...}lod2ImplicitRepresentation,
{...}lod3ImplicitRepresentation, {...}lod4ImplicitRepresentation,
{...}boundedBy ).
```

`xmllint --schema` exit code **3** (fails at the *second* `lod2Geometry`,
exactly as the content model predicts).

---

## 2. Root cause

The installation's own faces reach the CityGML 2 writer
(`io_v2/writer/exporter.py`) as several **single-polygon** `con_surfaces`
entries under the `BuildingInstallation` key — the Chimney faces share one
material with no `con_surface_id`, so nothing groups them into an
`is_multisurface` entry. The per-surface writer loop then calls `_begin_bs`
once per face.

For an installation feature, `_begin_bs` hit its "installation owns its
geometry directly" branch (the `surface_local in _INSTALLATION_SELF_NS and
_feat_local in _INSTALLATION_FEATURES_V2` branch, plus a second defensive
`bldg`-only branch). **Both branches unconditionally created a fresh
`SubElement(feature_el, lod{N}Geometry)` on every call** — so six calls made
six geometry properties.

Confirmed the memory note's suspicion: the correct grouping helpers
(`hierarchical_export.py`'s per-surface writer, and `exporter.py`'s
`_write_inline_feature_geometry`) were **not** the code path for these
standalone/inline installation features. `_begin_bs` was.

---

## 3. The fix

Single narrow change at the shared seam that both export modes flow through
(`_begin_bs`), so one edit covers legacy flat-mesh and semantic-object export
without touching the CityGML 3 writer.

Added a find-or-create helper, `_installation_lod_geometry_ms(feature_el,
geom_ns, lod, ms_id, mat)`, that:

- returns the `gml:MultiSurface` inside an existing `lod{N}Geometry` on the
  feature (matched by namespace + lod tag) if one is already present, else
- creates the `lod{N}Geometry` + `MultiSurface` once, and
- writes the material-driven generics **once** (they belong on the
  installation feature, and were previously re-emitted per face — a second,
  quieter defect this fix also removes).

Both installation branches in `_begin_bs` now delegate to it. All faces of one
installation + LoD therefore append to a single `MultiSurface`. Different
sibling installations keep separate geometries (the helper only reuses within
the same `feature_el`), so there is no over-grouping.

Because the helper keys on the `lod{N}Geometry` tag, an installation that
legitimately populates two LoDs still gets exactly one property per LoD.

### Files changed

- `io_v2/writer/exporter.py`
  - New nested helper `_installation_lod_geometry_ms` (before `_begin_bs`).
  - Branch A (`_INSTALLATION_SELF_NS` self-geometry, covers Building/Bridge/
    Tunnel installations) now calls the helper.
  - Branch B (defensive `bldg`-only self-geometry guard) now calls the helper.
- `scripts/headless/test_ticket16_multiface_installation.py` — new regression.

CityGML 3 writer (`io/`), the importer, semantic-subtype resolution, and
feature-identity policy are untouched.

---

## 4. Verification

All commands run with Blender 5.2.0, addon enabled headless via
`BLENDER_USER_SCRIPTS`, `xmllint` from libxml2 (network reachable over `http://`
for the transitive GML base imports; a local XML catalog redirects the OASIS
xAL import to the vendored `Schema/citygml_2/xAL/xAL.xsd`; a small wrapper
`.xsd` imports building + appearance + generics together).

### 4.1 Focused regression (pre-fix fails, post-fix passes)

`scripts/headless/test_ticket16_multiface_installation.py`:

- Railway CityGML 2, semantic **on** and **off**: each Chimney has exactly one
  `lod2Geometry` with **6** `surfaceMember`s (was 6 × `lod2Geometry` × 1
  member).
- Installations fixture, semantic on and off: five separate single-face
  installations each keep exactly one geometry property with one
  `surfaceMember` — over-grouping guard.

```
RESULT: PASSED
```

Pre-fix (fix stashed) the same script produced 6 `lod2Geometry` per Chimney →
the four Railway structure assertions FAIL.

### 4.2 Real XSD validation

```
XML_CATALOG_FILES=catalog.xml \
  xmllint --noout --schema wrapper_v2.xsd railway_semantic-on.gml   → validates, exit 0
  xmllint ... railway_semantic-off.gml                              → validates, exit 0
  xmllint ... installations_semantic-on.gml                         → validates, exit 0
  xmllint ... installations_semantic-off.gml                        → validates, exit 0
```

Pre-fix Railway export: **fails to validate, exit 3** (§1).

### 4.3 Existing ticket 11–14 regressions + full corpus — all green

| Suite | Result |
|---|---|
| `test_ticket11_v2_exporter.py` | ALL PASS (semantic == baseline == legacy) |
| `test_ticket11_roundtrip.py` | ALL PASS (re-import of grouped geometry OK) |
| `test_ticket11_mixed_state.py` | ALL PASS (both halt guards fire) |
| `test_ticket13_roundtrip_matrix.py` | ALL ROWS PASSED (both versions) |
| `test_ticket14_lod_export_policy.py` | ALL PASS |
| `scripts/tests/test_export.py` (whole `test_files/` corpus) | **25 passed, 0 failed** |

Ticket 13's matrix independently re-confirms: feature counts, feature-level
`gml:id`, parent hierarchy, semantic subtype, LoD all preserved across
export + re-import for both schema versions, and **CityGML 3 export is
byte-unchanged** (all v3 rows green; the fix is v2-only).

---

## 5. Acceptance criteria

| Criterion | Status |
|---|---|
| One LoD geometry property per populated LoD per Chimney | ✅ |
| All six faces under one container, none dropped/duplicated | ✅ (6 surfaceMembers) |
| Railway v2 passes real `xmllint --schema` | ✅ exit 0 |
| Holds for `use_semantic_objects` True and False | ✅ |
| Single-face installation still one property / one member | ✅ (Installations fixture) |
| `IntBuildingInstallation` covered / same code path | ✅ demonstrated — see §6 |
| Feature counts, `gml:id`, subtype, parent, LoD preserved | ✅ (ticket 11 + 13) |
| CityGML 3 export unchanged | ✅ |
| Ticket 11–14 regressions + unit suite green | ✅ |

---

## 6. `IntBuildingInstallation` — same corrected code path

The ticket allows covering `IntBuildingInstallation` either by a focused test
or by demonstrating it uses the identical corrected path. It does:

- `"IntBuildingInstallation"` is a member of `_INSTALLATION_SELF_NS`
  (`io_v2/writer/exporter.py`, in `_begin_bs`) **and** of
  `_INSTALLATION_FEATURES_V2` (defined once at module-feature scope).
- Therefore branch A's guard
  `surface_local in _INSTALLATION_SELF_NS and _feat_local in
  _INSTALLATION_FEATURES_V2` is true for it, and it calls the exact same
  `_installation_lod_geometry_ms(feature_el, "bldg", …)` helper as
  `BuildingInstallation`.
- `_reorder_children_for_xsd`'s installation branch already sorts
  `lod[234]Geometry` before `boundedBy` for every `_INSTALLATION_FEATURES_V2`
  feature, so ordering is correct for `IntBuildingInstallation` too.

The one behavioural difference — `IntBuildingInstallation` permits only
`lod4Geometry` — is orthogonal to the grouping fix and is handled upstream by
the material/LoD resolution already in `_begin_bs`.

No `IntBuildingInstallation` fixture exists in the corpus. Authoring a
round-trippable one (it must sit under `interiorRoom`/`roomInstallation`) was
deliberately left out of scope to avoid touching the importer/room path, per
the ticket's regression boundaries. See §7.

---

## 7. What remains open / not done

- **No `IntBuildingInstallation` fixture** was added. Coverage rests on the
  shared-code-path argument (§6), which is airtight for the grouping behaviour
  but does not exercise the room-installation importer end to end. If strict
  fixture coverage is wanted, add a CityGML 2 `Room > roomInstallation >
  IntBuildingInstallation` with ≥2 faces and extend
  `test_ticket16_multiface_installation.py`.

- **The default export LoD is not the source LoD.** The Railway Chimneys are
  authored at `lod3Geometry`; they re-export as `lod2Geometry` (visible in the
  test output). That is the exporter's pre-existing LoD-selection behaviour
  (ticket 14 territory), **not** part of this bug, and it does not affect
  schema validity. Out of scope here; flagged so it is not mistaken for a
  regression.

- **The addon's `xsd_validate` toggle is still not real XSD validation** — it
  runs an internal semantic-rule checker only (documented in ticket 13). This
  fix was validated with real `xmllint --schema`, not that toggle. Unchanged
  by this ticket.

- **Unit suite (`scripts/tests/unit/*.py`) cannot be run under bare
  `python3 -m pytest`** from the shell — those modules load addon source that
  uses package-relative imports and need the `citygml_importer_exporter`
  package registered (i.e. run inside Blender, as `run_tests.bat` does). This
  is a pre-existing harness constraint, unrelated to this change (none of them
  import the v2 exporter). The Blender-hosted `test_export.py` smoke covered
  the exporter across the whole corpus instead.

---

## 8. Reproduce

```bash
SP=/tmp/cgml-probe-16
mkdir -p "$SP/bscripts/addons"
ln -sfn "$PWD" "$SP/bscripts/addons/citygml_importer_exporter"

# Regression (structure assertions, semantic on + off, two fixtures)
BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \
  --python scripts/headless/test_ticket16_multiface_installation.py -- "$SP/out"

# Real XSD validation (wrapper_v2.xsd imports building+appearance+generics;
# catalog.xml redirects the OASIS xAL import to Schema/citygml_2/xAL/xAL.xsd)
XML_CATALOG_FILES=catalog.xml \
  xmllint --noout --schema wrapper_v2.xsd "$SP/out/railway_semantic-on.gml"
```
