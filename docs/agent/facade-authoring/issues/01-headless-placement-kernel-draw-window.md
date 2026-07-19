# 01 — Headless placement kernel: Draw Window (pure-Python)

**What to build:** The walking skeleton and the ML-readiness proof in one slice.
A single headless function `place_semantic_element(definition, surface_context,
placement)` that, given a wall `SurfaceContext` and a Window definition + a
rectangle on it, produces one **independent** paired opening: an opening-fill
object plus the matching wall interior ring, bound by a freshly minted **opening
link**, with every geometry identity re-minted so nothing is shared with any other
object. No UI, no operator, no selection, no `bpy.context` — every input is
constructed explicitly in Python. Authoring one window this way and exporting must
round-trip to valid CityGML 2.0 **and** 3.0. This clears the exporter's two dedup
traps (shared mesh-data block; reused `gml_polygon_id`) before any UI exists, and
doubles as the deep-learning hand-off proof (ADR 0004 D5/D7/D10).

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] `place_semantic_element` creates an opening-fill object + host-wall interior ring for one rectangle, with an `InteriorRingOpeningStrategy`.
- [ ] The function has **zero** dependency on selection / Edit-Mode / raycast / modal state / `bpy.context` / active area / region — all inputs are explicit (D10).
- [ ] The fill has its own mesh-data block (no linked duplicate) and freshly minted feature/polygon/ring/material ids; nothing reuses a source id.
- [ ] The fill and the wall interior ring both carry a shared **opening link** (D2); the fill is parented under the WallSurface via the opening relation.
- [ ] Exported to CityGML 2.0 and 3.0, the result passes xmllint and the ring/opening sync check.
- [ ] A **pure-Python headless test** constructs `FacadeElementDefinition`, `SurfaceContext`, and `PlacementRequest` directly (no UI/operator), calls the service, and asserts fresh ids, opening-link, ring creation, parent metadata, independent mesh data, and a valid v2 **and** v3 round-trip.
