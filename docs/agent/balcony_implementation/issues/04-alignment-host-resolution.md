# 04 — Alignment host resolution via `cgml_host_surface_id`

**What to build:** Generalize the alignment system's host lookup so
installations can participate. `shared/align_objects.py:83` resolves the host
wall from `obj.parent`, but ADR 0004 D4 parents a Balcony under the **Building**
— so Align Objects raises *"has no host WallSurface parent"* on a balcony.
`opening_subtype()` (line 74) also returns `""` for anything that is not a
Window or Door.

See `design.md` D5.

**Blocked by:** —

**Status:** ready-for-agent

- [ ] Host resolution consults `cgml_host_surface_id` first; `obj.parent` remains the fallback for legacy Window/Door objects that carry no host id.
- [ ] A host id that is **present but unresolvable** is reported as an inconsistency — never silently replaced by the Blender parent.
- [ ] `opening_subtype()` (or its replacement) recognizes `Balcony`, so neighbour-distance and collision checks compare like with like.
- [ ] `_footprint_rect` yields the balcony's façade silhouette: projecting all vertices onto the host plane collapses the protrusion depth, which is the intended behaviour and should be asserted rather than assumed.
- [ ] A headless test aligns two balconies on the same wall and one balcony against a window, covering both the host-id and the legacy-parent paths.
