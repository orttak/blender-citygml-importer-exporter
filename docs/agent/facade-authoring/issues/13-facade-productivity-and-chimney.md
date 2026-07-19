# 13 — Facade productivity + Chimney (post-MVP)

**What to build:** Productivity multipliers and the deferred fourth element, all on
the same placement service. Array-along-facade / horizontal / vertical / grid-fill
/ align-row / equal-spacing tools each resolve to repeated
`place_semantic_element` calls. **Chimney** is added here: "Draw Chimney" joins the
menu, with an `InstallationStrategy` (RoofSurface preferred; global-vertical shaft
with a host-roof-normal penetration cut by default, plus a toggle) and a parametric
chimney generator. May be pulled earlier if repository constraints make Chimney
trivial.

**Blocked by:** 09 (MVP stable).

**Status:** ready-for-agent

- [ ] Array / grid / row / equal-spacing tools place multiple elements via repeated `place_semantic_element` calls (no new authoring path).
- [ ] "Draw Chimney" is added to the menu with a RoofSurface-preferred `InstallationStrategy` and a parametric chimney generator (global-vertical shaft, roof-normal penetration cut, toggle).
- [ ] A chimney exports as `outerBuildingInstallation` with `cgml_parent_id` == Building, valid v2/v3.
- [ ] Batch-placed elements each have independent mesh data and fresh ids and survive the dedup traps.
