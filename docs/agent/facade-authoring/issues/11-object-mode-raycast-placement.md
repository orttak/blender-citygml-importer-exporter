# 11 — Object-Mode raycast/ghost placement + cross-surface stamp (post-MVP)

**What to build:** The "fewest clicks" enhancement, layered on the stable service.
In Object Mode, a right-click menu starts a modal whose ghost preview follows the
mouse over the surface (GPU overlay), the target face picked by **raycast** (not
manual selection), single-click / click-drag placing an element. Semantic Stamp
gains **cross-surface targeting**: move across different WallSurface objects and
place without reselecting faces. Every placement remains a thin call to
`place_semantic_element` — no second authoring path.

**Blocked by:** 09 (MVP stable).

**Status:** ready-for-agent

- [ ] An Object-Mode context menu starts a modal that ghost-previews and raycast-picks the target surface; single-click / click-drag places an element.
- [ ] The Object-Mode operator is a thin adapter that builds the three explicit arguments and calls the same service.
- [ ] Semantic Stamp can place across multiple WallSurface objects in one session without reselecting faces.
- [ ] Results are byte-identical in structure to Edit-Mode-authored elements and export valid v2/v3.
