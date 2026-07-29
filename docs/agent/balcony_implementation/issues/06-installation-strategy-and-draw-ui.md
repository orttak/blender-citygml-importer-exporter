# 06 — `InstallationStrategy` + Draw Balcony UI

**What to build:** The placement strategy for a wall-hosted installation (no
wall ring, no notch) and the Edit-Mode "Draw Balcony" entry, reusing
`CGML_OT_facade_draw`'s existing drag/snap/F9 machinery unchanged.

This supersedes `docs/agent/facade-authoring/issues/07-draw-balcony-installation-strategy.md`.

See `design.md` D3, D4, D5, D8, D10.

**Blocked by:** 01 (SIG3D codes — the export assertion below expects
`bldg:function=1000`), 03 (LoD), 04 (alignment host), 05 (generator)

**Status:** ready-for-agent

- [ ] "Draw Balcony" appears on the Edit-Mode face menu and places through `place_semantic_element` with an `InstallationStrategy`. The `NotImplementedError` branch for Balcony is removed.
- [ ] The dragged rectangle is the façade silhouette: horizontal = width, bottom edge = slab underside, top edge = parapet top. `depth` and `slab_thickness` are F9 parameters; `parapet_height` is derived and **not** editable in the redo panel (a two-way derivation oscillates, because F9 re-runs `execute()` on every change and the operator remembers its last values).
- [ ] A non-`WallSurface` host is an explicit error — *"Balcony placement currently supports WallSurface hosts only"* — never a silent fallback.
- [ ] The balcony makes no wall ring and no notch; it stores the drawn-on surface as `cgml_host_surface_id` and is parented to, and owned by (`cgml_parent_id`), the Building or BuildingPart.
- [ ] The object is linked into the semantic owner's canonical `BuildingInstallation(s)` collection using the **same shared helper the importer uses** (not a re-implementation — duplicate similarly named collections are an easy Blender mistake), and never into the host wall's collection. An unresolvable semantic owner fails loudly instead of falling back to the active collection.
- [ ] Export emits `bldg:outerBuildingInstallation` with `bldg:function=1000`, one `lod{N}Geometry > gml:MultiSurface`, valid against CityGML 2.0 and 3.0 (xmllint harness).
- [ ] A headless test places a balcony with no UI, asserting fresh ids, independent mesh data, `cgml_parent_id` == Building, `cgml_host_surface_id` == the drawn-on wall, and collection membership.
- [ ] Balcony is **not** wired into the mesh-copy Semantic Stamp path (`design.md` D10).
- [ ] Manual checks noted on the ticket: slab/parapet junction appearance; alignment overlay guides referencing the intended silhouette edge while drawing.
