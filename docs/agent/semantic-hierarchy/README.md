# Shared LoD3 Semantic Object Hierarchy — Plan

**Date:** 2026-07-16
**Branch:** `agent-implementation`
**Goal:** Window, Door, Balcony and Chimney become real, single, editable Blender objects for **both** CityGML 2 and CityGML 3, and either schema can be written back from that one common hierarchy without duplicate geometry.

**Read first:** [`../2026-07-16-semantic-hierarchy-investigation.md`](../2026-07-16-semantic-hierarchy-investigation.md) — runtime-verified investigation of why the hierarchy is missing. This plan builds directly on it and does not repeat its evidence.

---

## 1. What the investigation changed about the task

Five premises in the original task brief do not survive contact with the repo. Anyone picking up this work should internalise these before reading a single ticket.

### 1.1 There is no duplicate geometry today — this is an explosion, not a de-duplication

The brief warns against `Building mesh contains WallSurface geometry` **plus** `a separate WallSurface child object`. That state does not exist. Today a LoD3 Building imports as **one mesh**: 215 faces, ~215 material slots, semantics carried *only* in material names and material custom properties.

The hierarchical import path exists but is gated on rooms existing (`io_v2/reader/importer.py:1783`), and the LoD3 fixture has **zero** rooms — so it takes the flat path. The opening-object code at `io_v2/reader/importer.py:774-824` is **dead code** for this fixture.

So the work is turning **1 object into ~34**, not removing a duplicate. The risk profile is completely different.

### 1.2 The subtype resolver's priority order is inverted for the only real data we have

Both chimneys in the fixture carry **only** `<gml:name>Chimney 2</gml:name>`. No `bldg:class`, no `bldg:function`, no `bldg:usage`. The only `<bldg:function>2480</bldg:function>` in the file is on the Building itself.

The brief puts `name` at the **last** rung and forbids substring matching. Followed literally, both chimneys resolve to generic `BuildingInstallation` and the Chimney feature has **zero** coverage on the project's own baseline file.

**Resolution:** name stays last, but is matched by **tokenized exact equality**, never substring. See §2, decision 2.

### 1.3 Interior rings cannot be derived from child openings

Of the 41 `gml:interior` rings in the fixture:

| Owning feature | rings (v2) | rings (v3) | derivable from children? |
|---|---|---|---|
| WallSurface | 15 | 15 | yes — 15 windows |
| **Window / WindowSurface** | **15** | **15** | **no — a Window has no children** |
| **Door / DoorSurface** | **9** | **9** | **no** (and 9 rings for only 6 doors) |
| **RoofSurface** | **2** | **2** | **no — these are chimney penetrations** |

The roof rings were verified to be chimney holes: ring centroids `(-407.34, 429.13)` / `(-397.96, 428.92)` match chimney centroids `(-407.26, 429.09)` / `(-397.92, 428.99)` to ~8 cm. Chimneys are `BuildingInstallation`, **not** openings.

Deriving rings from child Window/Door objects would handle 15 of 41 rings and **silently destroy the other 26**, including both chimney holes.

**An interior ring is an intrinsic property of the polygon that owns it, not a function of that polygon's children.** The 15 rings inside Window surfaces prove this. Rings are therefore **stored**, never derived. See §2, decision 5.

Also note the 6 doors have **no** wall interior ring at all, while 15 windows have 15. Ring↔opening pairing is not 1:1 and must not be assumed so.

### 1.4 "Selected LoD Only" export does not exist

There is **zero** LoD filtering in either exporter — no `lod_filter`, `target_lod`, `export_lod`, or `selected_lod` anywhere in 5,880 lines of `io_v2/writer/exporter.py`. Every face exports regardless of LoD. `shared/lod_helpers.py` has `material_lod(mat)`, but the writer ignores it.

Current behaviour **is** "Preserve Available Higher-LoD Details". The brief says don't silently change behaviour — so we change nothing and simply *name* the active mode. "Selected LoD Only" is net-new work, deliberately **out of scope**. See §2, decision 10.

### 1.5 The baseline's `cityObjectMember: 2` is a measurement artifact

It is **1** element counted twice. The counting regex matches the opening *and* closing tag:

```python
"cityObjectMember": len(re.findall(r"cityObjectMember", t)),   # matches <core:...> AND </core:...>
"WallSurface":      len(re.findall(r"<con:WallSurface", t)),   # has "<" -> counts correctly = 9
```

`WallSurface: 9`, `Window: 15`, `Door: 6` are real. `cityObjectMember: 2` is not. Enshrining "2" as a parity target locks in a bug.

---

## 2. Decisions

Settled with the maintainer. Do not silently revisit these — if a ticket seems to require breaking one, stop and raise it.

| # | Decision | Why |
|---|---|---|
| 1 | **Full explode** to semantic objects, behind an import flag `use_semantic_objects`, **default OFF** until export parity is proven | The additive "keep the outer shell too" strategy leaves duplicate geometry, which the brief forbids. Flag keeps the existing pipeline default until parity is real. |
| 2 | Resolver priority: feature type → class → function → usage → typed generic attr → **tokenized-exact name** → `BuildingInstallation`. **No substring matching.** | The only real data is name-only (§1.2). Tokenization passes `"Chimney 2"` without opening the fuzzy-matching floodgates. |
| 3 | Export **preserves source semantics verbatim; never fabricates** class/function. Only Blender-authored objects (no source provenance) get an explicit codelist value | Source chimney has only a `gml:name`. Writing `<bldg:function>chimney</bldg:function>` invents data that was never there, and `chimney` is not a valid codelist value (the file uses numeric `2480`) — it would fail the schema validation the brief itself demands. |
| 4 | **Additive properties.** Keep `cgml3_feature` as-is. Add only genuinely new facts | `cgml3_feature` has **111 references across 20 files** and already stores the source feature type. A parallel `cgml_source_type` would drift. |
| 5 | Interior rings are **stored** on their owning surface, never derived. Pre-export **desync check halts export** and names the offending objects | Rings are intrinsic to their polygon (§1.3). Auto-sync is silent mutation; no check at all is silent corruption. |
| 6 | **Bidirectional** sync operators (`Ring → Opening`, `Opening → Ring`); the user picks. Never automatic | Ring-as-sole-SoT would snap a moved Window back and discard the edit, making the brief's own §6 test unpassable. |
| 7 | Local `.venv` to unblock testing now. The dependency pipeline repair is **separate, already-filed work** | See [`../fix-python-deps/issues/`](../fix-python-deps/issues/). Not this task's problem. |
| 8 | `shared/semantic_tree.py` — schema-neutral IR + thin per-schema renderers | This is **already the proven pattern here**: `io_v2/writer/geometry.py` re-exports `shared/writer_geometry.py`, injecting `qname`/`fmt` per schema. We follow it, not invent it. |
| 9 | Explicit `cgml_hierarchy_model` marker on the Building. **Hard error** on mixed state | Inference silently exports duplicate geometry when a Building has both an outer shell and semantic children. |
| 10 | LoD filtering **out of scope**. Keep current behaviour, name it in UI + export log | It doesn't exist today (§1.4); building it doubles the PR and the test matrix. |
| 11 | ElementTree-based baseline counts. Author Balcony/Chimney fixtures exercising the **whole** priority chain | The regex baseline is wrong (§1.5), and there is **no Balcony in any fixture** — zero test data for half the feature. |
| 12 | Sequence: shared core (pure-Python unit tests) → **v3 vertical slice** → **v2 vertical slice** | The brief sequences both importers before either exporter, leaving the IR unvalidated until after it's relied on twice. A wrong IR would mean reworking two importers. |
| 13 | Neutral role enum (`outer` / `interior`) + separate verbatim provenance string | `bldg:outerBuildingInstallation` is **v2-only vocabulary**; CityGML 3 has only `bldg:buildingInstallation`. Export version is user-selectable (`__init__.py:930`), so a v2→v3→v2 round-trip would lose the distinction. |

### 2.1 The property model

```python
# Chimney imported from CityGML 2
obj["cgml3_feature"]       = "BuildingInstallation"          # EXISTING - source feature type
obj["cgml_semantic_type"]  = "Chimney"                       # NEW - canonical normalized subtype
obj["cgml_source_role"]    = "outer"                         # NEW - schema-NEUTRAL role
obj["cgml_source_element"] = "bldg:outerBuildingInstallation"  # NEW - provenance only, never rendered
obj["cgml_schema_version"] = "2.0"                           # NEW
obj["cgml_subtype_origin"] = "name"                          # NEW - which rung resolved it

# Building container
obj["cgml_hierarchy_model"] = "semantic_objects" | "legacy_mesh"   # NEW - export branch selector
```

Render `cgml_source_role = "outer"` → `bldg:outerBuildingInstallation` (v2) / `bldg:buildingInstallation` (v3). The neutral role is what survives a cross-version round-trip; `cgml_source_element` is for provenance and debugging only.

---

## 3. Contracts that must not break

From the investigation's Q6, plus the proven export-corruption result. Any ticket that changes these shapes breaks round-trip:

| Contract | Where | Risk if broken |
|---|---|---|
| `structure_type == "hierarchical"` | `io/writer/exporter.py:1879, 2167, 2562` | building treated as flat; geometry lost |
| `structure_part == "outer_shell"` | `2035, 2169, 2212, 2564` | outer shell not found → **empty building on export** |
| `surface_id_map` (face_index → surface_id) | `2751-2757` | **invalidated by any mesh split or face reorder** |
| `filling_parent_surface_id` / `opening_surface_id` on materials | `1055, 4401` | openings detach from their wall |
| `cgml_parent_id` | `345` | BuildingPart / Installation nesting lost |
| Unfiltered mesh collection | **`1960`** | **every MESH in scope exports — proven to double-export** |

### 3.1 PROVEN: naive additive child objects corrupt the export

Not reasoned about — measured. Baseline export of the fixture is **correct today** and matches the source exactly:

```
Polygon: 186   Building: 1   WallSurface: 9   WindowSurface: 15   DoorSurface: 6   BuildingInstallation: 2
```

**Round-trip currently works. This is the contract to protect.**

Adding **one** child mesh under the Building (`structure_part="semantic_surface"`, `cgml3_feature="WallSurface"`) and re-exporting:

```
CHANGED Polygon:            186 -> 187
CHANGED WallSurface:          9 -> 10
CHANGED cityObjectMember:     2 -> 4      (i.e. 1 -> 2 real elements)
```

The culprit is **not** the `is_subfeature_mesh` check at line 774 — that loop correctly `continue`s past unrecognised `structure_part` values. It is the unfiltered collection at **`io/writer/exporter.py:1960`**:

```python
objs = [o for o in export_scope if o.type == "MESH" and _should_export_obj(o)]
```

`_should_export_obj` (1938-1957) returns `True` for everything when no export-type filter is set, and the loop at 3112 exports them all. **Any semantic-surface work must add an explicit skip here.** Reproduce with `scripts/headless/test_export_risk.py`.

---

## 4. What is already done for us

Do not rebuild these:

- **BuildingInstallation already becomes a Blender object and already parents correctly.** `Chimney 1` / `Chimney 2` are real MESH objects today, parented to the Building via `cgml_parent_id` → `_apply_part_parenting`. Balcony/Chimney work is **subtype resolution only** — no object creation.
- **The Window→WallSurface edge is already parsed.** `filling_parent_surface_id_by_poly_id` (`io/reader/geometry.py:747, 913, 1396-1399`) and `opening_surface_id` (`io_v2/reader/geometry.py:752`) already carry it. It lands on **materials** instead of `object.parent`. **No new XML parsing is required** — the hierarchy is recoverable from data already in the .blend.
- **`surface_id_by_poly_id`** (`geometry.py:746`) groups polygons by owning boundary surface — this is what creates WallSurface objects.
- **`surf_labels`** already carries `is_gml_interior_ring` per face.
- **Shared-logic-with-per-schema-adapter is an established pattern** (`io_v2/writer/geometry.py` → `shared/writer_geometry.py` with `qname`/`fmt` injected).

## 5. Known traps

- **The installed add-on symlink points at a different working copy.** `~/.config/blender/*/scripts/addons/blender_citygml_importer_exporter` → `blender-citygml-importer-exporter-citygml-multimodule`, **not this repo**. A naive headless run tests the wrong code. Stage a private scripts dir (see ticket 01).
- `bpy.ops.wm.read_factory_settings()` **must run before** `addon_enable`, or it silently disables the add-on again.
- **Two independent gates** block openings in CityGML 3, and both must be fixed: the Building branch rebuilds `candidates` from scratch and drops fillings (`io/reader/geometry.py:~332-337`); and `_FILLING_TAGS` only matches `con:Window`/`con:Door`, while the fixture uses `con:WindowSurface`/`con:DoorSurface` under `con:fillingSurface`. **Both spellings need support.**
- **The streaming importer is a second code path** (`io/reader/importer.py:~4484-4630`). Easy to forget; silently produces different results.
- **Mesh splitting invalidates `surface_id_map`** — face indices are only meaningful relative to the mesh they were computed on. Exploded buildings don't need the map (each object *is* one surface), but legacy single-mesh buildings still do. This is why decision 9's marker exists.

## 6. Open questions

Resolve by inspection at the start of ticket 06 — the desync check (ticket 09) cannot be written without the first:

1. **Why do 6 doors have no wall interior ring, while 15 windows have 15?** The pairing mechanism is unproven. `filling_parent_surface_id` is the likely carrier, but this has not been verified.

   **Answered (ticket 09).** `filling_parent_surface_id`/`opening_surface_id` (`io/reader/materials.py`) is a *wall-level* link only — which WallSurface a Window's faces belong to — never a ring-level link. There is no stored ring-to-opening id anywhere in the pipeline (`ExteriorPolyId`/`gml_ring_id` on a hole face's material point back at the *wall's own* polygon id, never at the opening's). The real pairing is **exact vertex-coordinate identity**: the importer creates a wall's `gml:interior` ring and its Window's matching outward-facing frame face from the same source `gml:Polygon` vertex list, so at import time the two are byte-identical in world space — verified exhaustively against the Railway LoD3 fixture (all 15 wall rings have an exact vertex match to exactly one Window sub-polygon, mm-level). `shared/ring_opening_sync.py::find_ring_opening_pairs` uses this directly: for a wall, pair its interior-ring faces to its child Window objects (narrowed first by `filling_parent_surface_id`) via nearest-vertex-loop distance, not by any id.

   Doors have no wall ring **by construction**, not omission: a Door is cut directly into its own wall's exterior boundary rather than creating a `gml:interior` hole — confirmed by inspection, the wall containing a Door has a notched (8-vertex/non-rectangular), not a hole-bearing, exterior boundary. Doors are therefore never candidates for pairing and can never be flagged as desynced (ticket 09 excludes them by feature type, not by trying and failing to find a ring).

2. **What are the 15 rings *inside* Window surfaces semantically?** Probably frame/glass. Affects what "a Window's geometry" means.

   **Answered (ticket 09).** Confirmed by direct inspection of the fixture XML: each Window's outward-facing frame face (one of six polygons modeling the window as a shallow box — frame face, sill, jambs) carries its own smaller, concentric `gml:interior` ring — a frame reveal / glazing boundary, inset roughly 10-12 cm from the outer edge. It is entirely internal to that Window's own geometry and unrelated to the wall it fills. `shared/ring_opening_sync.py` deliberately does not filter it out of the Window's candidate faces when pairing against a wall ring (see `_opening_candidate_faces`) — it is small and concentric, so it never wins the nearest-distance comparison against a wall's much larger hole outline, and excluding it would add complexity to defend against a case that never changes the winning match.
3. **Performance at city scale.** ~34 objects per building × thousands of buildings. The repo already has `ops/viewport_performance.py` and a `GEOMETRY_CACHE` instancing cache that the explosion may defeat. Not blocking, but measure before flipping the flag default (ticket 13).

   **Measured (ticket 08),** synthetic 100-building CityGML 3 file (18.19 MB, one `<bldg:Building>` cityObjectMember block duplicated 100× with every `gml:id` suffixed unique; each copy shares the same source coordinates, so this measures throughput/scene-shape, not a spatially realistic city layout — see `scripts/headless/make_multi_building_fixture.py`), headless `--background` import via `scripts/headless/measure_ticket08_perf.py`:

   | path | flag | time | objects | unique mesh datablocks | polygons |
   |---|---|---|---|---|---|
   | non-streaming | off | 31.2s | 300 | 300 | 22,700 |
   | non-streaming | on | 33.3s | 3,700 | 3,700 | 22,700 |
   | streaming | off | 21.6s | 300 | 300 | 22,700 |
   | streaming | on | 24.3s | 3,700 | 3,700 | 22,700 |

   Streaming is faster than non-streaming at this size regardless of the flag (already true before this ticket — unrelated to the explode). The explode itself adds ~25-28ms/building on top of either path (2.1s / 3700-300≈3400... i.e. ~34 extra objects × 100 buildings, at roughly constant marginal cost per building) — a 3,700-object scene explodes correctly with the flag on via streaming (37 objects/building × 100, exactly as expected; ticket 08's streaming fix holds at this scale).

   **Geometry-instancing cache interaction:** `unique_mesh_datablocks == mesh_object_count` in every row above — the `GEOMETRY_CACHE`/`LRUGeometryCache` hash-based mesh-sharing never triggered for these 100 duplicate-content buildings, on either path, with the flag on *or* off. So at least for this repo's current cache (a content-hash lookup, not a CityGML `ImplicitGeometry`/template mechanism), explode does not "defeat" instancing that was happening before — no instancing was observed happening at all for whole-building geometry, before or after this ticket. This means the `is_mesh_instance` skip added by ticket 06 (and mirrored into streaming by ticket 08) is a correctness guard for a case that this measurement did not manage to exercise, not a case proven to occur in practice; if some other import shape *does* land a Building on a cached/shared mesh, that Building is deliberately left un-exploded (flat) rather than risking a mutation of geometry shared with another object. Whether/how to make identical buildings actually instance is out of scope for ticket 08 - not investigated further here.

---

## 7. Ticket graph

```
01 harness ─┬─ 04 chimney/balcony subtype ── (tracer bullet: proves property model e2e)
            ├─ 06 v3 importer explode ── 07 v3 exporter ─┬─ 08 v3 streaming parity
02 resolver ┤                                            ├─ 09 desync + sync ops
            └─ 05 IR                                     └─ 10 v2 importer ── 11 v2 exporter ─┬─ 12 cross-version
03 fixtures ─────────────────────────────────────────────────────────────────────────────────┴─ 13 matrix + flip flag
14 LoD label (independent)
```

Work the frontier — any ticket whose blockers are all done. Clear context between tickets.
