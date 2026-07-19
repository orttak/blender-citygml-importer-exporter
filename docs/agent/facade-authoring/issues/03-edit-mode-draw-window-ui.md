# 03 — Edit-Mode Draw Window UI (thin adapter)

**What to build:** The first user-demoable gesture. From a selected face in Edit
Mode, a right-click menu drives the placement kernel to draw a Window — the whole
flow being: **select WallSurface → Tab → select target face → right-click → Draw
Window → place**. The operator is a **thin adapter**: it builds
`(definition, surface_context, placement)` from the user's face + click and calls
`place_semantic_element` — no geometry/semantics logic of its own. Reuse
Openings_Cutter's face-selection + snap + placement machinery; **remove** its
F8/F9 *invocation* bindings and the mid-flow type/interior dialog. Blender's native
F9 "Adjust Last Operation" redo panel is retained for post-placement adjustment
(ADR 0004 D9).

**Blocked by:** 02 (surface context) — which is blocked by 01 (kernel).

**Status:** ready-for-agent

- [ ] A "CityGML Facade ▸ Draw Window" item appears on the Edit-Mode face context menu; single-click drops a default-sized window, click-drag draws an exact rectangle.
- [ ] The operator builds the three explicit arguments from the selected face + click and calls `place_semantic_element`; it contains no geometry/semantics logic.
- [ ] Openings_Cutter's F8/F9 invocation bindings and the mid-flow type/interior dialog are removed; the type comes from the menu item.
- [ ] Blender's native F9 redo panel adjusts size/depth/frame/wall-offset after placement; there is no blocking dialog.
- [ ] Placement is a single undo step; the result exports valid to CityGML 2.0 and 3.0.
- [ ] A headless/UI test drives the full select-face → menu → place path on a real imported LoD3 wall.
