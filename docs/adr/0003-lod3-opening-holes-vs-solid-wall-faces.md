---
status: proposed
---

# LoD3 opening holes are not cut into wall surfaces

## Context

Once semantic-fallback coloring landed (appearance tickets 01–08), imported
LoD3 buildings correctly color every `WallSurface`, `RoofSurface`, `Window`,
`Door`, etc. But on real LoD3 data the window/door detail is not *visible*:
colors flicker in and out (Solid shading) or openings disappear entirely
(Material Preview). Coloring is correct; geometry is the problem, and the new
coloring merely made a pre-existing geometry limitation visible.

### Evidence — three real CityGML 2.0 files, no source appearance

Measured headless (Blender 5.2, `use_semantic_objects=ON`). "Gap" is the
distance between a Window/Door face and the coplanar wall face in front of it.

| File | Opening ↔ wall gap | Symptom | Affected |
| --- | --- | --- | --- |
| `lod3.gml` | ≈ **0 mm** (coplanar) | Z-fighting → flicker | 122 / 134 |
| `FZK-Haus-LoD3` | **> 5 cm** (recessed) | Occlusion → invisible | 13 / 13 |
| `BuildingsLOD3.gml` | **~4–5 cm** (recessed) | Occlusion → invisible | 484 / 496 (0 hard z-fight) |

The three files span the spectrum: coplanar, shallow-recessed, deep-recessed.
A symptom-level heuristic (e.g. "if gap ≈ 0, nudge the opening inward") only
catches the first file; it misses the recessed majority, where the wall must
actually be opened.

### Root cause (code-level)

`io_v2/reader/geometry.py` (`_rings_from_polygon` → the face-build loop around
lines 1461–1492) returns a polygon's rings as a flat list
`[exterior, interior₁, interior₂, …]` and emits **each ring as its own solid
n-gon face** (`faces.append(idxs)`):

- the **exterior ring** becomes one solid face spanning the whole wall,
  including the opening region — the hole is never cut;
- **each `gml:interior` ring** becomes a separate filled face (later flagged
  `Interior=True`).

So an opening's Window/Door fill-surface is added *on top of* (coplanar →
z-fight) or *behind* (recessed → occluded) a solid, un-holed wall. Both source
files model the hole correctly (`gml:interior` present: FZK 26, lod3 240,
Buildings 1018); the importer just does not honor it as a hole.

Blender supports the correct behavior: `mathutils.geometry.tessellate_polygon`
takes `[exterior, interior, …]` contours and returns triangles that leave the
hole open. A face cannot itself contain a hole, but a holed polygon can be
triangulated so the hole stays open. The importer simply does not use it.

## The constraint that makes the naive fix unsafe

Export and round-trip are **tightly coupled to the current "one face = one
ring" topology**:

- `io_v2/writer/exporter.py` reconstructs each `gml:Polygon` from mesh face
  loops — the exterior face's loop is the exterior ring, and each
  `Interior=True` face's loop (linked via `ExteriorPolyId`) is a `gml:interior`
  ring.
- The **ticket-09 export guard** compares a wall's interior-ring *face* to its
  Window *face* by vertex identity and **halts export on mismatch**.

Verified experimentally: importing `FZK-Haus` and triangulating its wall faces
(simulating holed tessellation) makes export fail immediately with
`N Window/wall-opening mismatch(es). Export halted`. (Note: a *baseline* FZK
import→export already trips this same guard — a separate round-trip issue worth
its own investigation.)

Therefore holing the wall as a one-line change in `geometry.py` would break the
export round-trip that appearance/semantic tickets 06–18 depend on. A correct
fix must change the exterior/interior-ring representation across **import,
export, and the ticket-09 sync** together, not the importer alone.

## Decision

**Target (proposed): separate the export/source ring data from the display
mesh.**

1. **Import** stores each polygon's exterior ring and interior rings (coords +
   `gml:id`s) as structured object data, independent of mesh topology — the
   authoritative source for export.
2. **Display mesh** is built with holed tessellation
   (`tessellate_polygon([exterior, …interiors])`), so the wall has a genuine
   open hole and openings are visible at any recess depth. This is
   input-shape-agnostic: it fixes coplanar, shallow-recessed, and
   deep-recessed uniformly, because it addresses the cause (un-holed wall), not
   the symptom (z-fight / occlusion).
3. **Export** emits rings from the stored ring data, not from mesh face loops.
4. **Ticket-09 sync** re-anchors its wall-ring ↔ Window pairing to the stored
   ring data (or a stable metadata key) instead of interior-ring face vertex
   identity.

Applies symmetrically to CityGML 3 (`io/reader/geometry.py`,
`io/writer/exporter.py`) once proven on CityGML 2.

The permanent target's sub-decisions were grilled and intentionally **deferred
until the interim's tessellation-validation data exists** (they depend on each
other and on how reliable `tessellate_polygon` proves to be):

- **D1 — ring-data storage:** use the existing JSON-in-custom-property pattern
  (precedent: `scene["cgml3_scan_feature_types"]`). Detail (minimal id+coords
  vs. richer reconstruction data) deferred pending tessellation validation.
- **D3 — pairing key:** no shared `gml:id` links a wall interior ring to its
  Window today (wall-level `filling_parent_surface_id` vs. ring-level
  `gml_ring_id`, no common key). A new linking key must be introduced at import
  time; design deferred pending D1.
- **D4 — streaming path:** follows the CityGML 2 proof, after D1/D3 settle.

## Decision — interim first (grilled 2026-07-18)

Ship the **opt-in, in-place "Cut Openings for Display" operator**
(`ops/cut_openings_display.py`, `cgml3.cut_openings_display`) first, validate
tessellation on the three files, then sequence the permanent fix. Confirmed
design:

| # | Decision | Rationale |
| --- | --- | --- |
| Sequencing | Interim first, permanent sequenced | Unblocks inspection now; interim's tessellation data de-risks the permanent display-mesh step (information investment, not pure throwaway cost) |
| Destructiveness | In-place + Blender Undo + report warning | Ticket-09 export guard is the real safety net (loud halt, not silent corruption); source CityGML untouched (re-import to export) |
| Marker | `obj["cgml_display_cut"] = True` | Doubles as export-warning marker + idempotency guard; not restore metadata; no Restore operator |
| Tessellation fallback | Skip polygon + dedup warning on failure | `tessellate_polygon` can also **silently** return bad triangles → trigger is exception **and** a lightweight area check (Σ triangle area ≈ exterior − Σ interior); leaving one opening uncut beats showing a broken one, and never aborts |
| Scope | Selection-aware (else whole scene), all surface types, **scene-wide world-space grouping** | `Interior`/`ExteriorPolyId` metadata exists in both `use_semantic_objects` modes; grouping must be scene-wide because the explode splits a polygon's exterior face and interior-ring faces into different objects |

The exporter emits a specific message when asked to export a
`cgml_display_cut` object (`io_v2/writer/exporter.py`
`_assert_ring_opening_sync`), instead of the generic ring/opening desync error.

### Validation (three files, `use_semantic_objects` ON, occlusion metric)

| File | Occluded before → after | Openings cut | Fallback |
| --- | --- | --- | --- |
| `lod3.gml` | 122 → 3 | 12 | 0 |
| `FZK-Haus-LoD3` | 13 → 0 | 4 | 0 |
| `BuildingsLOD3.gml` | 484 → 0 | 80 | 0 |

Colors are preserved (new hole triangles inherit the wall material; Windows
stay their palette blue). The scene-wide grouping was necessary: an earlier
per-object version cut only 1/80 on `BuildingsLOD3` because the explode put
79/80 interior rings in a different object from their exterior face.

## Consequences

- The permanent fix is an architectural change touching import geometry,
  interior-ring representation, the exporter, and the ticket-09 guard — it must
  be sequenced with the roundtrip headless tests (tickets 11/13/16/18) as
  guardrails, applied step by step, not as a single patch.
- Until it lands, LoD3 openings on real data remain visually wrong (flicker or
  hidden) even though they are imported and colored correctly.
- The separately-discovered baseline FZK round-trip guard failure is filed
  separately — see
  `docs/agent/semantic-hierarchy/issues/25-fzk-baseline-roundtrip-guard-failure.md`
  (a bug, not a design decision; and a possible input to the D3 pairing-key
  design). ADR ↔ issue are cross-linked, each complete in its own kind.

## Status

Interim **accepted and implemented** (`ops/cut_openings_display.py`,
validated on three files). Permanent target **accepted in shape**, its D1/D3/D4
details deferred until after the interim validation data informs them.
