# 07 — Draw Balcony + InstallationStrategy

**What to build:** Draw Balcony through the same Edit-Mode gesture and placement
kernel, using an `InstallationStrategy`: a balcony is a BuildingInstallation-like
object with **no wall ring**. It attaches to the drawn-on WallSurface as a
non-semantic `cgml_host_surface_id`, but is Blender-parented under and owned by the
**Building** (`cgml_parent_id`), so outliner nesting is never mistaken for lineage
(ADR 0004 D4). A parametric balcony generator produces the slab (optional railing /
side panels / supports) in the canonical asset frame. Exports via
`outerBuildingInstallation`.

**Blocked by:** 03 (reuses the Draw UI + kernel; adds the installation strategy +
generator).

**Status:** ready-for-agent

- [ ] "Draw Balcony" appears on the Edit-Mode face menu and places a balcony via `place_semantic_element` with an `InstallationStrategy`.
- [ ] The balcony makes no wall ring; it stores the drawn-on surface as `cgml_host_surface_id` and is parented/owned by the Building (`cgml_parent_id`).
- [ ] A parametric balcony generator emits clean, low-poly, per-polygon-id-stampable geometry in the canonical asset frame.
- [ ] Export emits `bldg:outerBuildingInstallation` on the Building with the correct installation codelist discriminator, valid to CityGML 2.0 and 3.0.
- [ ] A headless test asserts the balcony exports as an outer installation with `cgml_parent_id` == Building.
