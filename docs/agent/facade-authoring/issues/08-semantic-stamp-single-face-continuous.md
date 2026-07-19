# 08 — Semantic Stamp: single-face continuous

**What to build:** Fast replication of an existing element, the second foundational
workflow. The user first sets an active stamp source (select an existing
Window/Door/Balcony → *Capture as Stamp Source*, storing a
`FacadeElementDefinition`). Then: **select WallSurface → Tab → select the target
face once → right-click → Start Stamp → click repeatedly on that face → Esc.** The
modal captures the selected face's `SurfaceContext` **once at start** and reuses
Openings_Cutter's snap/placement machinery for **every click** — no face
re-selection between placements. Each click is a full independent placement (D5):
new mesh-data block, freshly minted ids, aligned, parented, sharing no identity
with the source. This is the "tik tik" gesture **without** the Object-Mode
raycast/ghost architecture. Cross-surface targeting is deferred (ticket 11).

**Blocked by:** 03 (needs the kernel + a source element; Door/Balcony become
stampable once 06/07 land).

**Status:** ready-for-agent

- [ ] Selecting an existing element and "Capture as Stamp Source" stores its `FacadeElementDefinition` as the active stamp source.
- [ ] The modal captures the selected face's `SurfaceContext` once at Start Stamp and places one element per click on that face, with no re-selection between clicks, until Esc.
- [ ] Each stamped instance has its own mesh-data block and freshly minted ids and shares no identity with the source.
- [ ] Collision with an existing opening defaults to warn (not block); "preserve size" keeps the source width/height.
- [ ] Stamp-N regression: stamping N elements exports **N** polygons (guards the two dedup traps).
- [ ] Each stamp placement is individually undoable.
