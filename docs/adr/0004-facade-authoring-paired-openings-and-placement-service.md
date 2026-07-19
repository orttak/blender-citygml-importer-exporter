---
status: accepted
---

# Facade authoring: paired openings, independent instances, one placement service

## Context

The addon needs fast in-Blender authoring of LoD3 facade elements (Window, Door,
Balcony, Chimney) that export as valid CityGML 2.0 and 3.0. An interactive tool
already exists — `Openings_Cutter/Openings_Cutter.py` (shipped 2026-05-13,
`12bbf85`) — but it writes an opening fill as a face **inside the wall mesh**,
while imported (exploded) data represents a fill as its **own object**, and its
UX is F8/F9 + Edit-Mode + a mid-flow dialog.

Three properties of the existing pipeline are hard constraints:

1. **The exporter reads rings from mesh face loops** and pairs a Window fill to
   its wall interior ring by **vertex identity** (`shared/ring_opening_sync.py`);
   the ticket-09 guard halts on mismatch. This is the seam ADR 0003 is
   redesigning, whose pairing-key question **D3** was left deferred.
2. **The exporter has two dedup traps** (`io_v2/writer/exporter.py:2465-2483`):
   it skips any object that shares another's **mesh-data block**, and any object
   whose materials reuse an already-exported **`gml_polygon_id`**.
3. **Installation ownership** is driven by the `cgml_parent_id` property, not by
   Blender parenting.

A **forward requirement** also shapes the design: a later deep-learning facade
detector must instantiate LoD3 elements (Window/Door/Balcony/Chimney) through the
*same* authoring functions used by the interactive tools. The placement service is
therefore committed to being headless and UI-agnostic from the start
(Decision 7), so manually drawn, stamped, and machine-detected elements are
structurally identical.

The full design lives in
`docs/agent/2026-07-19-facade-authoring-design.md`. This ADR records only the
commitments that are expensive to reverse.

## Decision

1. **Paired opening representation.** An Opening is two sides — an *opening fill*
   (its own object) and a *wall interior ring* (in the host wall mesh) —
   created and updated atomically. The existing `Openings_Cutter` is evolved
   into this; Sync (`ring_opening_sync`) remains a repair tool for drift.
   Balcony/Chimney stay separate BuildingInstallation-like objects with no ring.

2. **Opening link is authoritative.** An explicit shared id, minted at authoring
   time and written to both the fill object and the wall ring, is the primary
   fill↔ring pairing **key** — used identically by authoring, the edit-exit
   validation snapshot/diff, `ring_opening_sync`, and the exporter. Vertex
   identity is demoted to a legacy fallback for imported/hand-edited openings.
   **This discharges ADR 0003 D3** for authored data.

3. **Door topology is geometry-decided.** A door reaching the wall's lower edge
   is an *exterior-ring notch* (unpaired, single-sided); a floating door is an
   *interior ring + fill* (paired, like a Window). A user toggle overrides.

4. **Installation lineage is single.** Balcony/Chimney Blender-parent under the
   Building (== `cgml_parent_id`); the drawn-on surface is a non-semantic
   `cgml_host_surface_id`.

5. **Instances are fully independent.** Every placement gets its own mesh-data
   block and freshly minted ids (`gml_id`, polygon, ring, material, opening
   link). No linked duplicates; no reused geometry ids. Sharing lives only at
   the `FacadeElementDefinition` (parametric-preset) level. This is forced by
   the two dedup traps, and re-minting all geometry ids is mandatory, not
   optional.

6. **One placement service, per-kind strategies.**
   `place_semantic_element(definition, surface_context, placement)` is the sole
   sink for Draw, Stamp, Asset-drop, and future detection; strategies
   (interior-ring-opening / exterior-notch / installation) supply only the
   wall-effect and the parent.

7. **The placement service is headless and the sole authoring API.**
   `place_semantic_element` has **zero** dependency on Blender selection,
   Edit-Mode state, viewport raycast, modal-operator state, or the active
   area/region; every input is passed explicitly. Interactive Draw, Semantic
   Stamp, asset-preset placement, batch tools, and a future **deep-learning
   detector** are equal thin-adapter clients that each build the three explicit
   arguments and call the identical service. The ML hand-off boundary is a
   per-element `(FacadeElementDefinition, SurfaceContext, PlacementRequest)`
   proposal (element type + target surface + surface-local UV/size + optional
   confidence/topology override); the detector never emits meshes, ids, rings, or
   parenting. Optional provenance metadata (`source` ∈ manual_draw |
   semantic_stamp | asset_preset | deep_learning, plus
   `model_name`/`model_version`/`confidence`) records origin without altering the
   authoring path. There is **no** second "ML import" geometry path.

## Alternatives considered

- **Greenfield object-based stack** (separate objects + `cgml_parent_id`
  everywhere, as the originating prompt described): needs a second export path
  and fights the vertex-identity guard. Rejected.
- **Keep the in-mesh material-carried model unchanged**: reuses the export
  contract but keeps two shapes for a fill and can't cleanly support object-level
  stamp/select/parent. Rejected in favor of the hybrid.
- **Linked duplicates for stamping** (memory-light, "edit master updates all"):
  the mesh-data-block dedup trap skips every copy; a realize-on-export pass would
  pay the independent-instance cost anyway. Rejected.
- **One monolithic placement function**: branch thickets per new kind/effect;
  Draw/Stamp/detection differences leak in. Rejected for the strategy split.
- **Object-Mode raycast/ghost as the primary MVP entry**: fewest user clicks, but
  maximum engineering effort and it discards the working Openings_Cutter
  face-select + snap stack. Rejected as the MVP path; deferred to a later additive
  client of the Decision 7 service. The MVP is edit-mode face-select
  (Tab → select face → right-click → Draw), which reuses the existing machinery
  and makes the target surface explicit.

## Consequences

- The exporter and `ring_opening_sync` must prefer the opening link over vertex
  identity while still handling link-less imported openings — a migration branch,
  co-sequenced with ADR 0003's permanent ring-data work and the roundtrip
  headless tests (tickets 11/13/16/18).
- A stamp/export regression test is required: stamping N elements must export N
  polygons (guards the dedup traps).
- CityGML 3.0 round-trip of authored openings is a validation gate to verify
  against `io/writer/exporter.py`, not a further design choice.
- **Edit-exit integrity is automatic and change-directed.** On leaving Edit Mode,
  a handler diffs the opening/ring state it snapshotted on entry and runs the
  matching Sync direction (opening-only → Opening→Ring; ring-only → Ring→Opening;
  neither → no-op; both/ambiguous → **halt and ask** which side is authoritative).
  It is scoped to the edited object only (an opening fill, or a wall carrying
  opening-ring metadata) — never a full-model scan. Two explicit commands
  (validate-all-openings-in-building, validate-scene-before-export) cover the
  wider checks.
- A **pure-Python headless regression test** must construct
  `(FacadeElementDefinition, SurfaceContext, PlacementRequest)` directly, call the
  service with no UI/operator, and assert fresh ids, opening-link, ring/notch,
  parent/host metadata, and independent mesh data, round-tripping CityGML 2.0
  **and** 3.0. This is the readiness gate for the future ML client (Decision 7).
- **Authoring is edit-mode-first**: select surface object → Tab → select face →
  right-click → *Draw Window/Door/Balcony* → place, reusing Openings_Cutter's
  face/snap/placement stack with only its **F8/F9 invocation bindings** and
  **mid-flow type dialog** removed (Blender's native F9 "Adjust Last Operation"
  redo panel is retained). Object-Mode raycast/ghost placement and the DL client
  are additive later clients of the Decision 7 service, not MVP requirements. The
  MVP release boundary is Window + Door + Balcony + Semantic Stamp + edit-exit
  validation + the N-panel inspector; Chimney is post-MVP.
