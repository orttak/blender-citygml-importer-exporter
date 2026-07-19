# Facade Semantic Authoring, Drawing & Fast Asset Stamping — Design

**Status:** design accepted (grilled 2026-07-19). Supersedes the framing in
`docs/agent/2026-07-18-facade-semantic-drawing-and-asset-stamp-design-prompt.md`.
**Companion ADR:** `docs/adr/0004-facade-authoring-paired-openings-and-placement-service.md`.
**Related:** ADR 0002 (installation fallback retired), ADR 0003 (LoD3 opening
holes; this design discharges its deferred **D3** pairing-key question),
`CONTEXT.md` (glossary: opening fill, wall interior ring, opening link,
exterior notch, host surface, facade element definition, placement, semantic
stamp).

---

## 1. Executive Summary

Goal: make editing CityGML **LoD3 building facades** in Blender fast and
natural — the user draws or stamps Windows, Doors, Balconies and Chimneys
straight onto a facade, and the addon silently produces valid, exportable
CityGML 2.0 **and** 3.0 semantics.

The key finding that shapes everything: **this is not greenfield.** An
interactive facade tool already exists — `Openings_Cutter/Openings_Cutter.py`
(`surfacebox.draw_box` / `surfacebox.draw_polygon` + `surfacebox.type_dialog`,
first shipped 2026-05-13, commit `12bbf85`). It already draws openings on a
face plane with snapping and writes the surfaces the exporter needs. It is
*not* good enough for two reasons:

1. **UX friction.** It demands Edit Mode → select exactly one face → memorize
   **F8/F9** → drag → answer a mid-flow props dialog. Five steps, two of them
   undiscoverable. F-keys are a non-starter.
2. **Representation.** It writes the opening *fill* as a face **inside the wall
   mesh**, whereas imported (exploded) data represents an opening fill as its
   **own object**. Two shapes for the same thing.

This design **evolves** that tool rather than replacing it. The internal
representation is unified around one paired model and one **headless placement
service**; the UX is rebuilt around **Edit-Mode face-select + right-click quick
access**, reusing Openings_Cutter's face-selection and snap stack with only its
F8/F9 invocation bindings and mid-flow dialog removed.

The two workflows the whole design serves:

> **Draw:** select wall → **Tab** → select target face → right-click →
> *Draw Window* → place. Done.

> **Stamp:** capture a source window → select the target face once →
> *Start Stamp* → click, click, click on that face → Esc.

Everything else is the enabling layer beneath those two gestures. Both — and a
future **deep-learning detector** — are thin clients of one headless service
(D7/D10); a manually drawn, a stamped, and a machine-detected element are
structurally identical after creation.

**Edit-Mode-first is a deliberate MVP choice** (D9): it reuses the working
Openings_Cutter machinery, ships fastest, and makes the target surface explicit.
Object-Mode raycast/ghost "tik tik" placement is a documented **later**
enhancement — an additive client of the same service, never a first-release
requirement.

---

## 2. Decisions of record

These were each grilled individually; the ADR carries the hard-to-reverse ones.

| # | Decision | Consequence |
|---|---|---|
| D1 | **Hybrid paired representation.** An Opening = an **opening fill** (own object) + a **wall interior ring** (in the host wall mesh), created/updated atomically. Evolve `Openings_Cutter` into the service; **Sync stays a repair tool**. Balcony/Chimney are separate BuildingInstallation-like objects, no ring. | One representation, one export contract. |
| D2 | **Opening link.** An explicit shared id, minted at authoring time, is the **authoritative** fill↔ring pairing. Vertex-identity demotes to a legacy fallback. | Discharges ADR 0003 **D3**. Drift-proof pairing. |
| D3 | **Door topology is geometry-decided.** Reaches the wall's lower edge → **exterior notch** (unpaired). Floats clear → **interior ring + fill** (paired, like a Window). User toggle overrides. | Correct CityDoctor topology in both real cases; resolves ticket 15's hard case. |
| D4 | **Installation lineage.** Balcony/Chimney Blender-parent under the **Building** (== `cgml_parent_id`); the drawn-on surface is a non-semantic `cgml_host_surface_id`. | One hierarchy that means anything (§9). |
| D5 | **Independent instances.** Every placement makes its **own mesh-data block** and **re-mints all ids** (`gml_id`, polygon, ring, material, opening link). Sharing lives only at the **definition** level. | Survives the exporter's two dedup traps (§ below). |
| D6 | **Authoring requires exploded surfaces.** Surface Context = selected surface object + picked point. Merged building → inline one-click "split into surfaces" (not a hard error). | Each wall is already its own object → Edit Mode becomes optional. |
| D7 | **One entry, per-kind strategies.** `place_semantic_element(...)` is the single sink for Draw / Stamp / Asset-drop / future detection; strategies supply only the wall-effect + parent. | "One service" is real without false uniformity. |
| D8 | **Asset = parametric definition.** A serialized `FacadeElementDefinition` (+ named generator) is authoritative. Asset Browser / `.blend` come later as an additive front-end that resolves to a definition and calls the same service. | Library, Draw and Stamp all speak one language. |
| D9 | **Edit-Mode face-select primary.** The primary/MVP entry is **select surface → Tab → select target face → right-click → Draw Window/Door/Balcony → place**, reusing Openings_Cutter's face-select + snap stack. Only its **F8/F9 invocation bindings** and **mid-flow type/interior dialog** are removed; Blender's native F9 "Adjust Last Operation" redo panel stays. Type comes from the menu; interior-vs-notch is geometry-decided (D3). Object-Mode right-click raycast/ghost is a **later** additive client, not an MVP requirement. | Fastest delivery, maximum reuse, explicit target surface; preserves a future object-mode "tik tik" path. |
| D10 | **One headless placement service is the sole authoring API.** `place_semantic_element(definition, surface_context, placement)` has zero dependency on selection / Edit-Mode / raycast / modal state / `bpy.context` / active area / region. Interactive Draw, Semantic Stamp, asset-preset placement, batch tools, and the future DL detector are **equal thin-adapter clients**. ML boundary = per-element `(FacadeElementDefinition, SurfaceContext, PlacementRequest)` proposals; the detector never emits meshes/ids/rings/parenting. Optional provenance metadata records origin without altering the authoring path. No second "ML import" geometry path. | Manual, stamped, and machine-created elements are structurally identical (§8.3). Forward-compatible with DL facade detection. |

---

## 3. Current Repository Architecture (facts, with references)

### 3.1 Import

- **Building / BuildingPart / boundary surfaces** are parsed in
  `io_v2/reader/importer.py` (CityGML 2.0) and `io/reader/importer.py`
  (CityGML 3.0). `bldg:outerBuildingInstallation` /
  `interiorBuildingInstallation` edges are collected as
  `(parent_building_id, inst_id)` (`io_v2/reader/importer.py:1582-1597`).
- **Semantic explode** (`io/reader/semantic_explode.py`,
  `explode_building_into_semantic_objects`) splits a building mesh into **one
  object per boundary surface**, named by `surface_type` + `gml_id`
  (`_object_name`). Default **ON** (semantic-hierarchy ticket 13). This is why
  a WallSurface is its own object.
- **Surface semantics live on the material**: `surface_type`
  (`WallSurface`/`RoofSurface`/`GroundSurface`), plus per-surface ids
  `gml_polygon_id`, `gml_ring_id` (pattern `{poly}_0_`), `con_surface_id`,
  `gml_multisurface_id`. A face resolves to its surface via
  `polygon.material_index → material`.
- **Object-level identity**: `cgml_id`, `cgml_parent_id`, `cgml_semantic_type`,
  `cgml_schema_version`, `cgml_source_element`, `cgml_source_role`,
  `cgml_subtype_origin`, `cgml3_feature`.
- **Balcony/Chimney** are `BuildingInstallation`s classified by
  `shared/semantic_types.py` (class/function/usage → recognized codelist entry;
  `CANONICAL_TYPE_INSTALLATION_CODE`). See CONTEXT.md *Semantic subtype* /
  *Generic installation*.

**Answer to the prompt's key §5.1 question** — *"when the user selects a face,
can the code know which WallSurface it is?"*: **Yes, reliably.** In exploded
mode the selected *object* is the surface. In merged mode a face still resolves
via `material_index → material["surface_type"]` + the surface's `con_surface_id`.
This design **requires the exploded form** (D6), so the object answers it
directly — no face map or new mesh attribute needed.

### 3.2 Export

- `io_v2/writer/exporter.py` reconstructs each `gml:Polygon` from **mesh face
  loops**; a Window's outward face pairs with the wall's `Interior=True` ring
  face (`ExteriorPolyId`). The **ticket-09 guard** `_assert_ring_opening_sync`
  halts export on fill↔ring mismatch.
- **Installation ownership** is driven by the `cgml_parent_id` property, **not**
  Blender parenting (`exporter.py:585-588`) → `outerBuildingInstallation`.
- **Two dedup traps** (`exporter.py:2465-2483`) — decisive for D5:
  1. an object sharing another's **mesh-data block** (`__mesh_data__{name}`) is
     **skipped** (linked duplicates vanish);
  2. an object whose materials reuse an already-exported **`gml_polygon_id`** is
     **skipped** (even independent copies vanish if they kept source materials).
- Freshly-authored installations map through `cgml_semantic_type` →
  `CANONICAL_TYPE_INSTALLATION_CODE` (`exporter.py:1477-1492`).
- CityGML 3.0 export is the symmetric `io/writer/exporter.py`. Schema version is
  centralized in `shared/schema_version.py`.

### 3.3 Existing drawing tools & why they fall short

`Openings_Cutter/Openings_Cutter.py`:
`SURFACEBOX_OT_DrawBox` (rectangle, F8), `SURFACEBOX_OT_DrawPolygon`
(polygon, F9), `SURFACEBOX_OT_TypeDialog` (Window/Door + *Generate Interior*),
`create_joined_surfaces()` (writes ext-opening + optional interior-ring faces
into the active mesh, material-carried ids), plus a real snapping stack
(`build_opening_cutter_snap_cache`, `resolve_opening_cutter_snap_mouse`,
`get_selected_face_info`). Repair side: `shared/ring_opening_sync.py`
(`find_ring_opening_pairs`) + `ops/ring_opening_sync.py`. Display-only hole
cutter: `ops/cut_openings_display.py` (ADR 0003 interim).

Shortcomings, code-level:
- **Entry is F8/F9 + Edit-Mode + exact face selection** (`invoke` at
  `Openings_Cutter.py:1533`). Undiscoverable and heavy.
- **Mid-flow modal props dialog** (`invoke_props_dialog`, line 1436) interrupts
  the gesture and asks a question geometry can answer (D3).
- **Fill is written in-mesh**, diverging from the exploded-object form.
- **Window/Door only** — no Balcony/Chimney, no stamp, no asset library.

---

## 4. Critical Feature 1 — Draw an element on the selected wall

### 4.1 Interaction (D9) — Edit-Mode face-select primary

1. Select the wall/roof **object**, press **Tab** to enter Edit Mode, press **3**
   for face-select, and click the **target face**.
2. **Right-click** → **CityGML Facade ▸ Draw Window / Draw Door / Draw Balcony**
   (the MVP menu; Chimney is added when implemented). The menu item carries the
   type — **no type dialog**.
3. The element is placed on the selected face using Openings_Cutter's existing
   snap + placement machinery. **Single click** drops a **default-sized** element;
   **click-drag** draws an exact rectangle.
4. Size / depth / frame / wall-offset are editable afterward in Blender's native
   **F9 "Adjust Last Operation"** redo panel — **no blocking mid-flow dialog**.
   (Only Openings_Cutter's own F8/F9 *invocation* bindings are removed; the native
   redo panel is untouched.)

Interior-ring vs exterior-notch is decided by geometry (D3), not asked. The
explicitly selected face removes all target-surface ambiguity.

**Object-Mode raycast/ghost placement** (moving-mouse ghost preview via the GPU
overlay, target picked by raycast, "tik tik" click placement) is a documented
**later enhancement** and an additive client of the same placement service — it
must not gate the MVP.

### 4.2 On confirm, the placement service does everything

geometry created → aligned to the surface plane → oriented to the correct
outward normal → correct CityGML semantic class assigned → parented (Window/Door
under the WallSurface opening relation; Balcony/Chimney under the Building) →
**all ids minted fresh** → schema-neutral export metadata written → wall effect
applied (ring / notch / none) → one undo step. The user never picks a parent,
moves a collection, types a GML id, or names a target surface.

### 4.3 Per-element target rules (§2.2)

- **Window** — WallSurface only, inside wall bounds, no overlap with existing
  openings (overlap → warn, not block).
- **Door** — WallSurface only; topology auto-selected by D3; the "must touch
  ground" preference is the D3 override toggle.
- **Balcony** — attaches to a WallSurface (host), projects outward volume; a
  BuildingInstallation, not an opening (no ring).
- **Chimney** — RoofSurface preferred; **global-vertical shaft, host-roof-normal
  penetration cut** by default, with a toggle; a BuildingInstallation.
- Wrong surface type → operator refuses with a short message.

---

## 5. Critical Feature 2 — Semantic Stamp

Semantic Stamp is **inside the MVP** (Window/Door/Balcony) — fast replication of an
already-created element is one of the two foundational workflows, alongside Draw.

**Set the stamp source once:** select an existing Window/Door/Balcony →
*Capture as Stamp Source* (or pick a preset) → the source is stored as the active
`FacadeElementDefinition` (D8).

**MVP stamp flow — single-face continuous ("tik tik"):**

> select WallSurface → **Tab** → select the **target face once** → right-click →
> **Start Stamp** → **click repeatedly on that face** → **Esc** to finish.

The modal Stamp operator captures the selected face's `SurfaceContext` **once on
start** and reuses Openings_Cutter's snap/placement machinery for **every click** —
**no face re-selection between placements**. Each click is a full independent
placement (D5): new mesh-data block, freshly minted ids, aligned, parented, sharing
**no** identity with the source. This delivers the required "tik tik" replication
**without** pulling the Object-Mode raycast/ghost architecture into the MVP.

Because a placement re-mints every geometry id and never links mesh data, stamped
instances survive export unconditionally (§3.2 traps). "Preserve size" keeps the
source width/height; optional snap-to-grid / snap-to-row / wall-offset / scale
are placement parameters (§7). Collision defaults to **warn**.

Only **cross-surface automatic targeting** is deferred:
- **MVP:** continuous stamping on **one explicitly selected face** (SurfaceContext
  captured once at Start Stamp).
- **Later (Object-Mode/raycast phase):** move across **different WallSurface
  objects** without reselecting faces (ghost + raycast, §4.1).

### 5.1 Semantic Stamp vs. Asset-preset placement — the difference

They are the **same placement operation** (`place_semantic_element`, one code
sink), differing **only in where the template comes from**:

| | **Semantic Stamp** | **Asset-preset placement** |
|---|---|---|
| Template source | A **live object already in the scene** that you select | A **saved JSON preset** on disk (nothing in the scene yet) |
| Use it when | "Replicate *this exact* window I already have" | "Drop a standard curated/saved element" |
| Under the hood | Captures a `FacadeElementDefinition` **from the selected object** on the fly | **Loads** a `FacadeElementDefinition` from a `.json` preset |
| Result | Identical: new independent mesh, fresh ids, aligned, parented | Identical |

**Stamp = copy from a live scene object; Asset = load from a saved preset.** Both
then place identically. **Stamp ships in the MVP** (no library needed — the source
is just the selection); the **asset library is a later additive layer** (§H /
phase 7) that reuses the exact same placement path.

---

## 6. Texture-assisted fast manual placement (§4)

First release target is **manual**: the LoD2/LoD3 facade texture is visible, the
user stamps element centers over it. Options A (center-click, preserve size) and
B (two-corner rescale) are the two primary gestures already covered by §4.1
single-click vs click-drag. Options C (drag rectangle), D (array along facade /
grid fill) are Phase 6 productivity tools built on the *same* placement service.
Option E (texture-based suggestion) is Phase 7: a detector emits UV/plane
positions and calls `place_semantic_element` — the architecture allows it
precisely because there is one placement sink (D7); no new authoring path.

---

## 7. Surface coordinate system & alignment (§7)

For the picked surface build a local 2D facade frame:

```text
N = normalized surface-plane normal (from the object's WallSurface/RoofSurface)
V = normalize(globalZ - (globalZ·N) N)     # global Z projected onto the plane
H = normalize(V × N)
V = normalize(N × H)                        # re-orthogonalize
origin = a stable corner of the surface (min-uv corner)
```

Edge cases:
- **globalZ ∥ N** (roofs/near-horizontal): fall back to the surface's longest
  edge for `H`; for chimneys the shaft uses global vertical regardless (§4.3).
- **Tilted walls**: `V` follows the projected-Z, so the frame stays wall-aligned.
- **Triangulated / non-planar face**: fit a best plane; reject if max deviation
  > tolerance and report.
- **Back-facing normal**: orient `N` outward using the surface's own winding
  (the exporter's ring orientation is authoritative), not the raw face normal.

Placement transform (source asset canonical frame → target):

```text
M_target = [H, V, N, origin]
M_final  = M_target · inverse(M_source_canonical)
```

Copying preserves width/height/depth; only orientation and position change.
Canonical asset axes: **+X = width (right), +Y = height (up), +Z = outward
depth**, origin at the fill's outward-face center. All generators (§10) and the
`FacadeElementDefinition` obey this so any element stamps onto any surface.

---

## 8. CityGML semantic mapping

### 8.1 CityGML 2.0
- Window/Door → `bldg:Window` / `bldg:Door` under `bldg:WallSurface/bldg:opening`;
  fill is a MultiSurface, wall carries the `gml:interior` ring (floating case) or
  an exterior-ring notch (ground door, D3).
- Balcony/Chimney → `bldg:BuildingInstallation` via
  `bldg:outerBuildingInstallation` on Building, discriminated by
  class/function/usage codelist (`shared/semantic_types.py`).

### 8.2 CityGML 3.0
- Symmetric via `io/writer/exporter.py`; Window/Door remain Opening subtypes,
  installation via the construction/building module. The placement service is
  **schema-neutral**: it writes `cgml_schema_version`, `cgml_semantic_type`, and
  the material-carried ids; each versioned exporter renders its own XML. Verify
  the v3 opening/boundary relation round-trips authored elements (risk R2).

### 8.3 Deep-learning hand-off boundary (D10)

The forward vision: a future facade detector predicts LoD3 elements from imagery
and instantiates them in Blender through the **same** service. To keep this a
clean one-line integration, the boundary is fixed now:

- The detector is a **producer of placement proposals only** — it never generates
  Blender meshes, semantic objects, ids, rings, or parent relationships.
- Per detected element it emits a `(FacadeElementDefinition, SurfaceContext,
  PlacementRequest)` tuple: element type + reusable parametric props + the target
  `WallSurface`/`RoofSurface` (with its local frame + semantic identity) +
  surface-local UV/rectangle + size + optional `confidence` + optional topology
  override. Example proposal:

  ```text
  Window
  target_surface = wall_123
  center_uv      = (0.42, 0.61)
  width          = 1.20
  height         = 1.40
  confidence     = 0.91
  ```

- `place_semantic_element` then produces the **identical** geometry, semantics,
  ids, ring/notch topology, parenting, host metadata, and exporter metadata as a
  manually drawn or stamped element. A stamped Window and a DL Window are
  structurally identical after creation; only **provenance** differs (§12).
- **No** separate "ML import" geometry path is ever added — the detector stays a
  proposal producer and the service stays the only geometry-and-semantics sink.

---

## 9. Semantic hierarchy — two hierarchies, never conflated (§9)

- **Blender outliner** (what the user sees): Window/Door nested under their
  WallSurface object; Balcony/Chimney parented under the **Building** object.
- **CityGML semantics** (what exports): Window/Door via the WallSurface opening
  relation; Balcony/Chimney via `outerBuildingInstallation` on Building.

D4 keeps Blender parent == `cgml_parent_id` for installations, so no code ever
mistakes outliner nesting for lineage. The wall a balcony was drawn on is
`cgml_host_surface_id` (placement aid only). Optional Collection views may group
by host surface *visually* without real parenting.

---

## 10. Geometry generators (§8)

Preferred approach: **parametric Python generators** (D8), one per kind, low-poly,
clean topology, per-polygon-id-stampable. (Geometry Nodes deferred: hard to
stamp stable `gml_polygon_id`/`gml_ring_id` onto GN topology. Static template
meshes deferred: not parametric.)

- `generate_window(defn)` — opening surface; optional frame / glass inset / sill.
- `generate_door(defn)` — opening surface; optional frame / glass panel /
  threshold.
- `generate_balcony(defn)` — slab; optional railing / side panels / supports.
- `generate_chimney(defn)` — rectangular/circular shaft; roof penetration;
  optional cap.

Proposed home: `shared/facade_generators.py`. Each returns geometry in the
canonical asset frame (§7); the placement strategy transforms + re-mints ids.

---

## 11. Opening / wall topology (§10) — the robust approach

Chosen: **D (hybrid), realized as D1+D2.** The wall keeps its authoritative ring
data and the fill is its own object; they are bound by the **opening link** (D2),
not by fragile vertex identity. Display uses holed tessellation (ADR 0003's
direction) so the opening is actually visible; export emits the ring from the
stored/linked ring data. This is input-shape-agnostic (coplanar, shallow, deep
recess all handled) and drift-proof.

This design **discharges ADR 0003 D3**: authored openings carry the opening link
from birth, so no vertex-identity pairing is needed for them. Imported openings
without a link fall back to Sync's vertex-identity repair. The permanent ADR 0003
ring-data-storage work and this authoring work should land together on the same
seam.

### 11.1 Edit-exit validation & Sync safety

Manual mesh edits can silently desync a fill from its ring. So **on leaving Edit
Mode, integrity is validated automatically** — but never as a blind one-direction
Sync. The handler:

1. **On Edit-Mode entry**, snapshots the opening/ring geometry state of the edited
   object(s).
2. **On Edit-Mode exit**, diffs entry-vs-current and acts by which side changed:
   - **opening changed only** → auto **Sync Opening → Ring**;
   - **ring changed only** → auto **Sync Ring → Opening**;
   - **neither changed** → do nothing;
   - **both changed / ambiguous** → **stop and ask** which side is authoritative
     (no silent guess).
3. **Pairing key** for the snapshot/diff/Sync is the **opening-link id (D2)** —
   the same key used by the exporter; vertex identity is the legacy fallback only
   for link-less imported openings.
4. **Scope is strictly local**: the diff runs **only** when the edited object is
   an opening fill, or a wall mesh carrying opening-ring metadata/materials.
   Unrelated edits (GroundSurface, RoofSurface without openings, other objects) →
   immediate no-op. **Never a full-building scan on every edit-exit.**

Because the fill and the ring are **separate objects** (D1), a single-object edit
session can only change one side; "both changed / ambiguous" arises only under
multi-object Edit Mode or from drift accumulated in earlier unvalidated sessions.

Two **explicit** commands cover wider checks, separate from the automatic local
handler: *validate-all-openings-in-active-building*, and an optional
*validate-scene-before-export*. There is **no** existing mode-change handler in the
addon today (verified) — this is a new, additive integrity layer.

---

## 12. ID & parent management (§14)

Per placement, mint and write:
- object `gml_id` / `cgml_id` (via `make_gml_id`, `io_v2/writer/helpers.py`
  pattern, uniqueness-checked);
- fresh material `gml_polygon_id`, `gml_ring_id` (`{poly}_0_`), `con_surface_id`,
  `gml_multisurface_id` — **mandatory** or the exporter skips the instance (§3.2);
- **new** `cgml_opening_link` on both the fill object and the wall ring
  face/material (D2);
- `cgml_parent_id` = WallSurface (openings) or Building (installations);
- `cgml_host_surface_id` = drawn-on surface (installations);
- `cgml_schema_version`, `cgml_semantic_type`, LoD via
  `shared/lod_helpers.py` (`opening_lod_for_version`, `promote_opening_host_lod`).
- **Provenance** (D10, optional, non-behavioral): `cgml_source` ∈ `manual_draw` |
  `semantic_stamp` | `asset_preset` | `deep_learning`, plus `cgml_model_name`,
  `cgml_model_version`, `cgml_confidence`. These record *origin only* and **must
  not** alter the authoring path — a DL Window and a stamped Window differ solely
  in these fields.

Duplicate-id collisions are structurally impossible for stamps because ids are
minted per placement against the used-id set.

---

## 13. Blender UI / context menu (§11)

### 13.1 Primary entry — Edit-Mode face context menu (D9)

The **primary** menu appends to the **Edit-Mode mesh face context menu**
(`VIEW3D_MT_edit_mesh_context_menu`), reached by *select object → Tab → 3 →
select face → right-click*. MVP items only:

```text
CityGML Facade
├── Draw Window
├── Draw Door
├── Draw Balcony
└── Start Semantic Stamp
```

**Chimney is NOT listed until implemented** (post-MVP). "Place Selected Asset"
appears only once the asset library ships. The Object-Mode `VIEW3D_MT_object_
context_menu` submenu (with raycast placement) is added with the later Object-Mode
enhancement, not the MVP. **No addon F-key is the primary path**; Blender's native
F9 redo panel is retained for post-placement adjustment.

### 13.2 N-sidebar "LoD3 Element" inspector panel

A context-sensitive N-panel (`CGML_PT_lod3_element`) is the **persistent
inspection and parameter-editing surface** for the active LoD3 element — **not** a
Draw/Stamp entry point. When a Window / Door / Balcony / Chimney is the active
object, it shows *only that element's* relevant fields:

- **Metric:** width, height, depth, sill / wall-offset.
- **Semantic:** element type, host surface (`cgml_host_surface_id`), semantic
  parent (`cgml_parent_id`).
- **Integrity:** opening-link status (linked / link-less-legacy / unpaired), and
  geometry validity (in-sync / desynced / needs-validation), consistent with the
  edit-exit check (§11.1) and the exporter guard.

Editing a metric field re-drives the placement geometry for that element. When no
LoD3 element is active, the panel is empty/collapsed.

### 13.3 Facade tools sidebar panel

`CGML_PT_facade_tools`: active surface (type / id / parent Building), Create row
`[Window][Door][Balcony]` (Chimney added when implemented), active stamp source +
`[Start Stamp]`, placement toggles (preserve size, snap grid/row, wall offset,
collision check, door-touches-ground override). Nothing more.

---

## 14. Operator & class sketches (§16)

New module `shared/facade_placement.py`:

```python
@dataclass
class SurfaceContext:
    object_name: str
    semantic_id: str
    semantic_type: str          # WallSurface | RoofSurface | ...
    building_id: str
    face_indices: list[int]
    origin_world: Vector
    normal_world: Vector
    horizontal_axis_world: Vector
    vertical_axis_world: Vector
    width: float
    height: float

@dataclass
class FacadeElementDefinition:
    semantic_type: str          # Window | Door | Balcony | Chimney
    asset_type: str
    width: float; height: float; depth: float
    frame_thickness: float; wall_offset: float
    material_refs: list[str]
    generator_name: str
    source_object_name: str | None
    door_touches_ground: bool | None = None   # None = auto (D3)

@dataclass
class PlacementRequest:
    position_uv: tuple[float, float]
    size_override: tuple[float, float] | None = None
    rotation_override: float | None = None
    snap: SnapOptions | None = None
    # provenance (D10) — records origin only, never changes the authoring path
    source: str = "manual_draw"   # manual_draw | semantic_stamp | asset_preset | deep_learning
    model_name: str | None = None
    model_version: str | None = None
    confidence: float | None = None

def place_semantic_element(
    definition: FacadeElementDefinition,
    surface: SurfaceContext,
    placement: PlacementRequest,
) -> bpy.types.Object:
    """Sole, HEADLESS authoring sink for Draw, Stamp, Asset-drop, future DL
    detection (D7/D10). Zero dependency on selection / Edit-Mode / raycast /
    modal state / bpy.context / active area / region — every input is explicit."""
```

Per-kind strategies (dispatch inside `place_semantic_element`):
`InteriorRingOpeningStrategy` (window / floating door — cut ring, create fill,
write opening link, parent under WallSurface), `ExteriorNotchStrategy` (ground
door — notch exterior ring, create leaf), `InstallationStrategy` (balcony /
chimney — no wall change, parent under Building, set `cgml_host_surface_id`).

Operators (`ops/facade_authoring.py`) are **thin adapters** that build the three
explicit arguments and call the service — no geometry/semantics logic of their
own. MVP: `CGML_OT_facade_draw` (`cgml.facade_draw`, Edit-Mode face-select entry),
`CGML_OT_facade_stamp` (`cgml.facade_stamp`), `CGML_OT_split_surfaces` (inline
explode for D6). Later: `CGML_OT_place_asset` (`cgml.place_asset`, with the asset
library) and an Object-Mode raycast/ghost variant of `facade_draw`. Edit-exit
integrity (§11.1) is a **handler** (mode-change), not an operator. Menu/panels:
`CGML_MT_facade_context` (Edit-Mode face menu), `CGML_PT_lod3_element`
(N-panel inspector), `CGML_PT_facade_tools`.

---

## 15. Files to change (§17)

| File | Change |
|---|---|
| `Openings_Cutter/Openings_Cutter.py` | Extract alignment/UV/snap helpers; retarget fill creation to a **separate object**; remove the F8/F9 *invocation* bindings and the mid-flow type/interior dialog; keep the snap stack. Becomes the guts of `InteriorRingOpeningStrategy`. |
| `shared/facade_placement.py` *(new)* | `SurfaceContext`, `FacadeElementDefinition`, `PlacementRequest` (incl. provenance), headless `place_semantic_element`, strategies. |
| `shared/facade_generators.py` *(new)* | Parametric generators (§10). |
| `ops/facade_authoring.py` *(new)* | Thin-adapter Draw / Stamp / Split-surfaces operators (Edit-Mode face-select); Place-asset + Object-Mode raycast variant later. |
| `ops/edit_exit_validation.py` *(new)* | Mode-change handler: entry snapshot, exit diff, change-directed local Sync (§11.1); explicit validate-building / validate-scene commands. |
| `ui/` (new panels + menu) | `CGML_MT_facade_context` (append to `VIEW3D_MT_edit_mesh_context_menu`), `CGML_PT_lod3_element` (N-panel inspector), `CGML_PT_facade_tools`. |
| `io_v2/writer/exporter.py`, `io/writer/exporter.py` | Prefer `cgml_opening_link` over vertex identity in `_assert_ring_opening_sync`; emit rings from stored/linked ring data (co-sequenced with ADR 0003). |
| `shared/ring_opening_sync.py` | Opening-link-aware pairing; vertex identity becomes the fallback. |
| `presets/facade/*.json` *(new)* | Asset definitions (§16 below). |

## 16. Existing code to reuse (§18)

- Snapping: `build_opening_cutter_snap_cache`, `resolve_opening_cutter_snap_mouse`,
  `get_selected_face_info`, the GPU overlay/`draw_callback`.
- Ring/UV mechanics: `create_joined_surfaces` internals, `make_exterior_opening_material`,
  `make_interior_material_from_source`, `assign_uvs_from_source_mapping`.
- Explode: `explode_building_into_semantic_objects` (D6 inline split).
- Subtype/appearance: `shared/semantic_types.py`, `shared/semantic_appearance.py`,
  `CANONICAL_TYPE_INSTALLATION_CODE`.
- LoD: `shared/lod_helpers.py`. IDs: `make_gml_id`. Sync: `find_ring_opening_pairs`.

---

## 17. Risks & edge cases (§19)

- **R1 — exporter dedup traps** (§3.2): the single highest risk; mitigated by D5
  (mint all ids, own mesh data). Add a headless test that stamps N windows and
  asserts N polygons export.
- **R2 — CityGML 3.0 opening round-trip** for authored elements: verify against
  `io/` exporter; treat as a validation gate, not a design change.
- **R3 — ticket-09 / opening-link migration**: exporter must prefer the link but
  still handle imported link-less openings (Sync fallback).
- **R4 — ground vs floating door misclassification** near the tolerance band:
  expose the D3 override; show which topology was chosen in the redo panel.
- **R5 — non-planar / degenerate faces** (§7): reject with a clear message.
- **R6 — merged imports**: inline split (D6), never a dead end.
- **R7 — undo**: every placement is one operator step; stamp places are
  individually undoable.
- **R8 — edit-exit ambiguity** (§11.1): "both sides changed" must never silently
  guess a Sync direction — halt and ask. Mitigated by change-directed diffing and
  the opening-link key; kept cheap by strict local scoping (no full-model scan).
- **R9 — headless purity** (D10): any hidden dependency in `place_semantic_element`
  on selection/`bpy.context`/raycast breaks the DL client. Guarded by the
  pure-Python headless test (§18), which calls the service with no UI at all.

---

## 18. Test plan (§20)

- **Pure-Python headless (ML-readiness gate, D10):** construct
  `(FacadeElementDefinition, SurfaceContext, PlacementRequest)` directly — **no UI,
  no operator** — call `place_semantic_element`, and assert a valid Window **and**
  Door with fresh ids, opening-link, ring/notch, parent/host metadata, and
  independent mesh data; export + re-import through CityGML 2.0 **and** 3.0. This
  is the proof the kernel is ready for the DL client.
- Unit: surface frame math (§7) incl. roof/tilted/globalZ-parallel; D3
  ground-vs-floating classifier; id-minting uniqueness.
- Headless (Blender): Draw window on exploded WallSurface → export v2 **and** v3
  → xmllint valid + ring/opening in sync; Stamp N → N polygons export (R1);
  ground door → exterior notch, no wall sliver; balcony/chimney →
  `outerBuildingInstallation`, `cgml_parent_id` == Building; round-trip
  (import → author → export → re-import) preserves the opening link.
- **Edit-exit validation (§11.1):** edit only the fill → auto Sync Opening→Ring;
  edit only the ring → auto Sync Ring→Opening; edit nothing relevant → no-op and
  no full scan; edit both (multi-object) → halt and prompt. Verify the handler is
  a no-op for a GroundSurface/other-object edit.
- Reuse the xmllint harness (semantic-hierarchy tickets 16/18).

---

## 19. Phased implementation plan (§13, revised)

**MVP release boundary = Window + Door + Balcony + Semantic Stamp + edit-exit
validation + N-panel inspector.** Window is the first *technical slice* because it
proves the paired model, opening-link, export path, edit-exit Sync, and N-panel;
the same service then extends to Door and Balcony. Chimney is post-MVP.

1. **Surface Context + inline split (D6, D9 entry).** Resolve selected face's
   surface object → `SurfaceContext`; local frame; validation; Edit-Mode face
   context-menu skeleton; inline "split into surfaces". *Unit tests.*
2. **Draw Window via the headless service (D1/D2/D5/D7/D10).**
   `place_semantic_element` + `InteriorRingOpeningStrategy`; opening link;
   id re-mint; independent mesh; undo. *Pure-Python headless test + v2/v3
   round-trip export test.*
3. **Window integrity + inspection.** Edit-exit change-directed validation & Sync
   (§11.1); context-sensitive N-panel LoD3 Element inspector (§13.2). *This
   stabilizes the foundation before extending kinds.*
4. **Draw Door (D3).** Same kernel; geometry-decided exterior-notch vs.
   interior-ring topology + `ExteriorNotchStrategy`; user override toggle.
5. **Draw Balcony (D4).** `InstallationStrategy`; balcony generator; Building
   ownership (`cgml_parent_id`) + `cgml_host_surface_id`; installation export.
6. **Semantic Stamp — single-face continuous (D5/D9).** Capture the source
   definition once; modal captures the selected face's `SurfaceContext` **once at
   Start**, then **click repeatedly on that one face** (no re-selection); collision
   warn; Esc. Proven with Window, then enabled for all supported MVP definitions.
   Cross-surface targeting is deferred to phase 9. *Stamp-N → N-polygons
   regression.*
7. **→ Release MVP** once Window + Door + Balcony + Stamp are all usable via the
   Edit-Mode right-click workflow, with edit-exit validation and the N-panel.
8. **Asset library (D8).** JSON `FacadeElementDefinition` presets + registry +
   `Place Selected Asset`. (Asset Browser front-end later.)
9. **Object-Mode raycast/ghost placement.** "tik tik" additive client of the same
   service (ghost overlay + raycast surface pick); Object-Mode context menu.
10. **Deep-learning client (D10).** Detector emits `(definition, surface_context,
    placement)` proposals → `place_semantic_element` (no new authoring path, §8.3).
11. **Facade productivity + Chimney.** Array / grid / row fill on the same service;
    **Chimney** added to the menu + `InstallationStrategy` when implemented (may be
    pulled earlier if repository constraints make it trivial).

---

## 20. Success criteria (§14) — unchanged, restated against this design

Draw: Object Mode → right-click wall → *Draw Window* → click → done. Stamp:
select window → *Start Semantic Stamp* → tik tik across the facade → Esc. Each
resulting object has correct geometry, is aligned to its surface, has fresh ids,
correct parent, exports to CityGML 2.0 **and** 3.0, shares no id with its source,
and is undo/redo-clean. The two workflows are the fixed points; nothing in the
architecture may compromise them.
