# 07 — Draw Balcony + InstallationStrategy

**Status:** superseded

Balcony authoring was designed in full and now lives in
`docs/agent/balcony_implementation/` — see `design.md` for the decisions and
`issues/01`–`07` for the work. `issues/06-installation-strategy-and-draw-ui.md`
is the direct successor to this ticket.

The original sketch below is kept for provenance. It remains accurate in shape
(installation with no wall ring, `cgml_host_surface_id` for the drawn-on
surface, Building-owned via `cgml_parent_id`, exported as
`outerBuildingInstallation`), but the design added the parts it did not cover:
the silhouette-rectangle gesture and derived parapet height, schema-validated
generator params, LoD resolution and encoding-specific normalization, alignment
host resolution, the SIG3D codelist migration (ADR 0005), and the open-shell
attachment rule.

---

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

- [ ] "Draw Balcony" appears on the Edit-Mode face menu and places a balcony via `place_semantic_element` with an `InstallationStrategy`.
- [ ] The balcony makes no wall ring; it stores the drawn-on surface as `cgml_host_surface_id` and is parented/owned by the Building (`cgml_parent_id`).
- [ ] A parametric balcony generator emits clean, low-poly, per-polygon-id-stampable geometry in the canonical asset frame.
- [ ] Export emits `bldg:outerBuildingInstallation` on the Building with the correct installation codelist discriminator, valid to CityGML 2.0 and 3.0.
- [ ] A headless test asserts the balcony exports as an outer installation with `cgml_parent_id` == Building.
