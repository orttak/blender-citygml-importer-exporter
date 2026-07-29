# Balcony authoring design

**Status:** accepted (grilled 2026-07-29)
**Governs:** `docs/agent/balcony_implementation/issues/01`–`08`
**Sits under:** ADR 0004 (facade authoring), ADR 0008 (installation codelist)
**Supersedes:** `docs/agent/facade-authoring/issues/07-draw-balcony-installation-strategy.md`

This document records the decisions behind Balcony (and, by construction,
Loggia) authoring. It assumes ADR 0004: `place_semantic_element` is the sole
headless authoring sink, every placement gets fresh ids and its own mesh data,
and per-kind strategies supply only the wall-effect and the parent.

---

## Terminology and invariants

Terms used with exactly these meanings throughout. If Chimney, Dormer or Roof
Terrace docs start reusing them, lift this section to
`docs/agent/facade-authoring/terminology.md`.

| Term | Meaning |
|---|---|
| **Balcony** | A `bldg:BuildingInstallation` projecting outward from a WallSurface. Canonical semantic type `Balcony`; SIG3D `bldg:function` `1000`. |
| **Loggia** | A recessed balcony. Not a distinct CityGML concept — exports as a Balcony (`1000`). "Loggia" survives only as a Blender-side template name. |
| **Parapet** | The balustrade above the slab. `solid` or `glass` in this scope. |
| **Semantic owner** | The Building or BuildingPart that owns the installation, recorded in `cgml_parent_id`. Also the Blender parent (ADR 0004 D4). |
| **Geometric host** | The WallSurface the balcony was drawn on, recorded in `cgml_host_surface_id`. Non-semantic: it never implies lineage. |
| **Attachment plane** | The host WallSurface's plane. Every open boundary edge of the balcony lies in it. |
| **Open shell** | The balcony's geometry: a MultiSurface with no polygon on the attachment plane. |
| **Component role** | A per-face authoring label (`slab_top`, `slab_bottom`, `slab_edge`, `parapet_outer`, `parapet_inner`, `parapet_top`, `parapet_side`) stored as `cgml_component_role` on that face's own material. |

**Invariants**

1. A face's component role lives on the unique authored material assigned to
   that face. Any material-merge, slot-dedup or cleanup pass must preserve it —
   losing the material loses the role.
2. `cgml_component_role` is a distinct key from `cgml_semantic_type`. Roles are
   never written into the semantic-type key, and never exported to CityGML in
   this scope.
3. Derived quantities are never persisted. `parapet_height` is always computed
   as `height - slab_thickness`.
4. The semantic owner, the geometric host and the outliner collection are three
   independent relationships and must not be collapsed into one another.

---

## Decisions

Thirteen decisions were taken during the design session; they are recorded here
as ten, because two of them are codelist decisions that belong in an ADR and two
others are facets of the same "three separate relationships" rule. The mapping,
so nothing looks dropped:

| Session decision | Recorded as |
|---|---|
| 1 — flat MultiSurface + component roles | D1 |
| 2 — adopt the SIG3D codelist | ADR 0008 |
| 3 — write SIG3D, read legacy 5xxx too | ADR 0008 |
| 4 — Loggia code and recess scope | D9 |
| 5 — dragged rectangle semantics, derived parapet | D3 |
| 6 — semantic owner vs geometric host | D5 |
| 7 — open shell at the attachment plane | D2 |
| 8 — schema-validated `params` | D6 |
| 9 — WallSurface hosts only | D4 |
| 10 — LoD resolution and normalization | D8 |
| 11 — Balcony outside mesh-copy Stamp | D10 |
| 12 — `solid`/`glass` parapets only | D7 |
| 13 — collection membership | D5 |

### D1 — One installation, flat MultiSurface, roles labelled but not exported

A Balcony is a single `bldg:BuildingInstallation` whose faces all land in one
`lod{N}Geometry > gml:MultiSurface`. No `bldg:boundedBy` thematic surfaces are
written in this scope.

This is what the project's own reference LoD3 output does. In
`test_files/Building/CitySmith/CS1_lod3_enhanced.gml` the balcony is exactly this shape,
while the chimney in the same file uses `boundedBy RoofSurface/WallSurface`
plus an xlink-only aggregating `lod3Geometry` — both shapes exist in the wild,
and the addon's exporter already produces the flat one for installations
(`io_v2/writer/exporter.py`, `_installation_lod_geometry_ms`). Choosing it
costs zero exporter change and is round-trip stable from day one.

Every face nevertheless carries a permanent `cgml_component_role`. Upgrading to
thematic surfaces later (`slab_top → OuterFloorSurface`,
`slab_bottom → OuterCeilingSurface`, parapet faces → `WallSurface`) then
becomes a labelling read, not a geometry rewrite.

The honest limit: roles are not written to CityGML, so they do not survive an
export/import round trip. If thematic surfaces are adopted, import must
re-derive roles from geometry.

### D2 — Geometry is an open shell attached to the host wall

No polygon is generated on the attachment plane. A rear face there would be
coplanar with the host WallSurface — a duplicate/intersecting-surface signal to
geometry checkers and a viewport z-fighting source (the class of bug already
hit in `facade_window_display_offset_fix`). The reference balcony is likewise
open: of its 32 edges, 10 are used once, and all of them lie in a single plane
on the wall side.

Closedness buys nothing here: installation geometry is written as
`gml:MultiSurface`, which carries no closure requirement (a `gml:Solid` would
have forced the opposite decision).

Validation is on the **generated attachment vertices**, not on the
`wall_offset` parameter: every boundary edge must lie in the host plane within
the repository's geometric tolerance, **and at least one boundary edge must
exist** — otherwise a generator that mistakenly emitted a closed shell would
pass the check vacuously.

### D3 — The dragged rectangle is the façade silhouette

```
horizontal drag  → width
bottom edge      → underside of the slab
top edge         → top of the parapet
vertical extent  → total façade-projected height
```

`depth` and `slab_thickness` are numeric redo (F9) parameters.
`parapet_height` is **derived** (`height - slab_thickness`) and is neither
stored nor editable.

Deriving in the other direction was rejected for a Blender-specific reason: the
F9 redo panel re-runs `execute()` on every property change and the operator
remembers its last values (see the leak already commented at
`ops/facade_authoring.py:316`), so a two-way derivation oscillates. The drawn
rectangle is the single source of truth — which is also what the alignment
system needs, since `OpeningRect` compares real TOP/BOTTOM/LEFT/RIGHT edges
(`shared/alignment_geometry.py:150`).

Guards: `height <= slab_thickness` is a hard error (negative parapet). A very
low parapet is a **warning only** — it is a plausibility hint, not a building-code
check, and refusing to draw a real 40 cm parapet on an existing building would
be worse than drawing it.

### D4 — Host surfaces: WallSurface only

`SurfaceContext` for a wall defines `u` horizontal, `v` vertical, `n` outward,
and the generator maps width→u, height→v, depth→n. A RoofSurface breaks every
one of those meanings (`v` is no longer "up", `depth` becomes an upward
extrusion, the attachment-plane rule loses its sense, and the parapet's
vertical reference becomes ambiguous). An unsuitable host is an explicit error,
never a silent fallback:

> Balcony placement currently supports WallSurface hosts only.

A roof terrace is a separate placement model (`roof_terrace`), out of scope. It
must not arrive as a conditional branch inside the wall balcony generator.

### D5 — Ownership, host and collection are three separate relationships

Per ADR 0004 D4, unchanged: Blender-parent and `cgml_parent_id` are the
Building or BuildingPart; the drawn-on WallSurface is recorded only as
`cgml_host_surface_id`.

Consequence the alignment system must absorb: `shared/align_objects.py:83`
resolves the host from `obj.parent`, and `opening_subtype()` returns `""` for a
Balcony — so Align Objects raises *"has no host WallSurface parent"* on a
balcony today. Host resolution is generalised to consult
`cgml_host_surface_id` first, with `obj.parent` kept as the legacy fallback for
Window/Door. **A host id that is present but unresolvable is reported as an
inconsistency, never silently replaced by the Blender parent.**

The object is linked into the semantic owner's canonical
`BuildingInstallation(s)` collection, resolved through the *same shared helper*
the importer uses — not a re-implementation, which in Blender easily produces
two identically named collections. It is not linked into the host wall's
collection. If the semantic owner cannot be resolved, placement fails loudly
rather than falling back to the active collection.

This matters beyond tidiness: the exporter inspects collection names
(`_object_in_disabled_inline_collection`, `io_v2/writer/exporter.py:2379`), so
authored and imported balconies living in different collections would respond
differently to visibility and bulk operations.

### D6 — Generator parameters: schema-validated `params`

`FacadeElementDefinition` gains `params: dict[str, object]`. Common placement
dimensions (`width`, `height`, `depth`, `wall_offset`, …) stay explicit fields;
only type-specific values go into `params`.

Each registered generator owns a parameter schema (allowed keys, types,
defaults, ranges, enumerations), declared in the **generator/strategy layer,
not the UI**, so headless placement, JSON presets, tests and a future ML client
all normalize through the same source. Normalization runs **inside**
`place_semantic_element` (ADR 0004 D7 makes it the sole sink — a caller-side
contract could be bypassed) and is additionally exposed as a public helper for
UI/preset preview. After normalization `params` is immutable.

Two constraints on the dataclass change, both load-bearing:

- Existing field defaults must be preserved — 14 call sites construct
  `FacadeElementDefinition(semantic_type=…, width=…, height=…)` and rely on
  them.
- `door_touches_ground` stays `bool | None = None`. `None` is the AUTO state
  that all of ADR 0004 D3 depends on (`shared/facade_placement.py:214`).

Balcony schema in this scope:

| Key | Type | Default | Constraint |
|---|---|---|---|
| `slab_thickness` | float | 0.15 | 0.05 – 0.50, `< height` |
| `parapet_type` | enum | `solid` | `solid` \| `glass` |
| `glass_thickness` | float | 0.02 | only with `parapet_type=glass` |

### D7 — Parapet types: `solid` and `glass` only

Face count is not free here: ADR 0004 D5 plus the exporter's dedup trap require
a **distinct material per face**, because polygon identity lives on the
material (`shared/facade_placement.py:1308`).

| Parapet | ~faces | 20 balconies |
|---|---|---|
| `solid` | ~10 | ~200 polygons |
| `glass` | ~6 | ~120 polygons |
| `vertical_bars` (5 m @ 0.15 m) | ~140 | ~2800 polygons |

`vertical_bars` is deferred — and the stronger reason is semantic, not
performance: CityGML LoD3 does not model railing bars, the SIG3D guide asks for
a simplified balustrade body, and the reference dataset uses a solid parapet.
This is a CityGML authoring tool, not an architectural renderer.

Its future representation is undecided: a simplified panel, a texture-based
appearance on a simple panel, or an exporter-level change to polygon identity.
An interior-ring "perforated ngon" is **not** the cheap option it looks like —
ring orientation, multiple interior rings, triangulation and round-trip are all
places this repository has already been burned (ADR 0003, `ring_opening_sync`,
the export-error ring guards).

Materials reuse what exists: the authored-glass path
(`_assign_authored_window_glass`) for the panel, `SEMANTIC_PALETTE["Balcony"]`
(`CGML_Balcony`, amber `#D6A83E`) for the body. No parallel material vocabulary
is invented.

### D8 — LoD is resolved at placement, normalized at export

**Resolution chain (shared placement service, all authored elements):**

```
object_lod(host)                    → use if present
→ else resolve from the host's materials   (_infer_lod_from_materials)
→ else 3, with a visible warning
```

The middle step is not optional. Neither importer stamps an object-level LoD
(only `dem:lod` for relief); imported LoD lives on materials
(`io_v2/reader/materials.py:710`, `io/reader/materials.py:855`). Without it,
`object_lod(host)` returns `None` on essentially every imported building, the
fallback fires every time, and inheritance never actually works.

The resolved value is written to the canonical `lod` property only —
`cgml3_lod` is left alone (the exporter reads `lod` first and treats
`cgml3_lod` as a compatibility fallback; writing both creates two sources of
truth).

A malformed host LoD does **not** block drawing. `object_lod()` and
`read_lod_value()` collapse "absent" and "malformed" into the same `None`, and
a bad value almost always comes from imported third-party data the user cannot
fix mid-draw. Both cases warn; the malformed case echoes the offending value.

**Encoding normalization (exporter, per schema version):**

| | valid installation LoD |
|---|---|
| CityGML 2.0 | 2, 3, 4 — `Schema/citygml_2/.../building.xsd:141` defines `lod2/3/4Geometry` only |
| CityGML 3.0 | 0–3 — the shipped `Schema/citygml_3/` tree contains **no** `lod4*` element at all |

LoD 0/1 cannot be written for a v2 installation, and LoD 4 cannot be written
for anything in v3. This is a live defect path, not a hypothetical: the v3
exporter builds geometry element names by interpolation
(`f"lod{lod}MultiSurface"`, `io/writer/exporter.py:5761` and ~12 siblings), so
a stray `lod=4` fabricates a `con:lod4MultiSurface` that no schema defines and
writes it silently.

Policy: an authored Balcony targets LoD 2 or 3. A LoD 4 value inherited from a
CityGML 2 source is preserved on v2 export and normalized to 3 with a warning
on v3 export. Because the placement service does not know the target encoding,
it records the resolved host LoD and the **exporter** performs the
encoding-specific normalization.

Manual LoD override is deferred: the N-panel shows a read-only "Target LoD". If
it is ever added it must be an explicit `inherit / 2 / 3` enum, not a free
number.

### D9 — Loggia is semantic/display-only in this scope

The Loggia template generates inward geometry and an installation with
`bldg:function=1000`. **Host wall geometry and topology are not modified.**

Three statements kept deliberately separate, because conflating them would let
a future reader conclude the recess problem is already solved:

1. In this scope there is no recess of any kind.
2. If visual openness is wanted, ADR 0003's tessellation display-cut
   (`ops/cut_openings_display.py`) is available — it changes the wall's display
   tessellation, **not** its CityGML topology or geometry.
3. A real geometric recess is a separate topology-aware authoring **and** export
   ticket. It is not forbidden on principle; a boolean modifier is not required;
   and display-cut alone does not constitute one.

Nothing here precludes it: the data a future recess would need
(`cgml_host_surface_id`, the footprint in the host's UV frame, depth) is
already written.

### D10 — Balcony is outside the mesh-copy Stamp workflow in this scope

`definition_from_source_object` rejects any source whose `cgml3_feature` is not
a Window (`shared/facade_placement.py:295`), and Stamp duplicates the source
mesh rather than regenerating it. For a balcony that is the wrong primitive:
the geometry must be rebuilt in the target wall's frame (depth follows the new
normal), and a copied mesh loses `params`, leaving a balcony that can no longer
be edited parametrically.

Repeat authoring in this scope: draw again (F9 remembers the parameters), then
align. A later parameter-copy workflow reconstructs the balcony from its
canonical definition on the target host; it depends on D6 landing first.

---

## Deferred, explicitly

| Item | Why | Revisit when |
|---|---|---|
| `boundedBy` thematic surfaces on the installation | Flat MultiSurface matches the reference output and needs no exporter change; roles are already labelled | Consumers actually need face-level semantics |
| `vertical_bars` parapet | ~140 faces/balcony under per-face polygon identity; not what LoD3 models | A simplified/textured representation is measured, or polygon identity changes |
| Parameter-copy Stamp for Balcony | Needs the schema + generator registry first | After D6 ships |
| `roof_terrace` (RoofSurface host) | A different coordinate and attachment model | Separate generator/placement mode |
| Physical Loggia recess | Topology-aware authoring + export work | Separate ticket; see D9 |
| Manual LoD override | No concrete use case; invites mismatched `lod2/lod3Geometry` on one surface | A real use case appears |

## Manual check items

Not automated — judgement calls that a headless assertion would only pretend to
cover:

- Loggia faces sitting inside the wall volume: z-fighting against the wall
  surface in the viewport.
- The slab/parapet junction's appearance at typical viewing distances.
- Alignment overlay guides referencing the intended silhouette edge while
  drawing a balcony.

## Open verification (finding, not a decision)

Do authored Windows/Doors currently export as `lod2*`? Nothing in
`place_semantic_element` writes an LoD property, and the exporter defaults to
`"2"`. Their LoD may be arriving via material properties instead — this must be
checked. **If it is broken, the fix belongs in the shared placement path, not
in the balcony generator**, or the same bug repeats for Window, Door, Balcony
and later Chimney.

## Ticket map

Infrastructure first, so the generator and UI never need a workaround:

| # | Ticket | Blocked by |
|---|---|---|
| 01 | SIG3D installation codelist migration (ADR 0008) | — |
| 02 | Schema-validated `params` + generator registry | — |
| 03 | Shared LoD resolution and propagation | — |
| 04 | Alignment host resolution via `cgml_host_surface_id` | — |
| 05 | Balcony generator (solid/glass, component roles) | 02 |
| 06 | `InstallationStrategy` + Draw Balcony UI | 03, 04, 05 |
| 07 | Loggia template | 06 |
| 08 | LoD2-vs-LoD3 authoring parity harness (CitySmith fixtures) | — |
</content>
