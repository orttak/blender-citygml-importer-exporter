# 07 — Loggia template (semantic/display-only)

**What to build:** A Loggia template: the same installation placement, with
geometry generated **inward** (along `-n`) instead of outward. Host wall
geometry and topology are not modified.

See `design.md` D9.

Loggia is not a distinct CityGML concept — it exports as a Balcony
(`bldg:function=1000`), which is also what the resolver has always concluded
(`"loggia"` maps to canonical type `Balcony`). "Loggia" survives only as a
Blender-side template name and, incidentally, in the object name the exporter
writes as `gml:name` — which no logic reads, by design.

**Blocked by:** 06

**Status:** ready-for-agent

- [ ] "Draw Loggia" places an installation whose geometry extends inward from the host plane; the host wall's mesh is untouched.
- [ ] It exports as `bldg:outerBuildingInstallation` with `bldg:function=1000`, valid v2 and v3.
- [ ] The UI states plainly that no wall opening is created.
- [ ] **Manual check (required):** faces sitting inside the wall volume z-fight against the wall surface in the viewport. The precedent fix nudged the *display* geometry rather than the kernel (`facade_window_display_offset_fix`, `ops/cut_openings_display.py`) — evaluate whether the same treatment is warranted here. This is a visual judgement call; do not automate it.
- [ ] The ticket does **not** implement any recess. Three things stay separate in whatever is written down: (1) no recess in this scope; (2) ADR 0003's display-cut changes wall *tessellation/display*, not CityGML topology or geometry; (3) a real geometric recess is a separate topology-aware authoring **and** export ticket — not forbidden, not requiring a boolean modifier, and **not** satisfied by display-cut alone.
