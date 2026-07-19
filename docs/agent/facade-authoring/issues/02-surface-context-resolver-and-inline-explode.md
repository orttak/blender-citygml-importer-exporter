# 02 — Surface Context resolver + inline explode

**What to build:** Turn a user-selected face into the `SurfaceContext` the
placement kernel consumes — outward normal, local horizontal/vertical facade axes,
origin, surface type, owning building, and dimensions — correct for vertical
walls, tilted walls, roofs, and the global-Z-parallel case. If the active object
is a merged (un-exploded) building rather than per-surface objects, offer a
one-click split into semantic surfaces and then resolve (ADR 0004 D6). The
resolver is pure/headless so it can also be fed programmatically later.

**Blocked by:** 01 (defines the `SurfaceContext` contract the resolver must satisfy).

**Status:** ready-for-agent

- [ ] Resolving a selected WallSurface/RoofSurface face yields a correct facade frame and surface metadata (type, semantic id, owning building, width/height).
- [ ] Frame math is correct for vertical, tilted, and roof surfaces, and degrades sensibly when the surface normal is parallel to global Z.
- [ ] Outward orientation follows the surface's own winding (exporter ring orientation authoritative), not the raw face normal.
- [ ] A merged building offers an inline one-click split into per-surface objects, after which resolution succeeds.
- [ ] A non-planar or degenerate face is rejected with a clear message.
- [ ] Unit tests cover the frame math (vertical/tilted/roof/globalZ-parallel) and the merged→split path.
