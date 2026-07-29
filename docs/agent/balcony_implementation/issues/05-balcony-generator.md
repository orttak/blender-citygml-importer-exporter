# 05 — Balcony generator (solid/glass parapet, component roles)

**What to build:** The parametric geometry generator, headless and free of any
Blender context beyond mesh construction. It emits an **open shell** in the
host surface's frame: slab plus parapet, with no polygon on the attachment
plane.

See `design.md` D1, D2, D3, D7.

Frame mapping: `width → u`, total silhouette `height → v`, `depth → n`
(outward). `parapet_height` is derived as `height - slab_thickness` and is
never stored.

**Blocked by:** 02 (parameter schema + registry)

**Status:** ready-for-agent

- [ ] Registered as a generator with the schema: `slab_thickness` (float, default 0.15, range 0.05–0.50), `parapet_type` (enum `solid` | `glass`), `glass_thickness` (float, default 0.02, `glass` only).
- [ ] `height <= slab_thickness` is a hard error. A very low derived parapet warns only — it is a plausibility hint, not a building-code check.
- [ ] No polygon is generated on the attachment plane.
- [ ] Validation runs on the **generated attachment vertices**, not on the `wall_offset` parameter: every boundary edge lies in the host plane within the repository's geometric tolerance, **and at least one boundary edge exists** (otherwise an accidentally closed shell passes vacuously).
- [ ] Every face carries `cgml_component_role` on its own unique authored material: `slab_top`, `slab_bottom`, `slab_edge`, `parapet_outer`, `parapet_inner`, `parapet_top`, `parapet_side`. The key is distinct from `cgml_semantic_type` and is not exported.
- [ ] Each face keeps a distinct `gml_polygon_id` (ADR 0004 D5 and the exporter dedup traps), and roles survive any material/slot cleanup the placement path performs.
- [ ] Materials reuse what exists: the authored-glass path (`_assign_authored_window_glass`) for the panel, `SEMANTIC_PALETTE["Balcony"]` (`CGML_Balcony`) for the body. No new material vocabulary.
- [ ] `vertical_bars` is **not** implemented — see `design.md` D7 for the deferral and its reasons.
- [ ] A pure-Python headless test builds the geometry from a definition alone and asserts face count, boundary-edge planarity, role coverage and id uniqueness.
