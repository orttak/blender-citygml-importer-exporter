# 10 — Asset-preset library (post-MVP)

**What to build:** An additive front-end for placing **saved** elements. A serialized
`FacadeElementDefinition` (JSON preset + named generator) is loaded from a library
and placed through the *same* placement service — this is the Asset half of the
Stamp-vs-Asset distinction (Stamp captures from a live scene object; Asset loads
from disk). Adds a preset registry and a "Place Selected Asset" action. Both
resolve to `place_semantic_element`; no new authoring path.

**Blocked by:** 08 (reuses the definition/placement path proven by Stamp).

**Status:** ready-for-agent

- [ ] JSON `FacadeElementDefinition` presets are defined and loaded by a registry.
- [ ] "Place Selected Asset" resolves a preset to a definition and calls `place_semantic_element` — identical result shape to a drawn or stamped element.
- [ ] Placing an asset re-mints all ids and mesh data (survives the dedup traps) and exports valid v2/v3.
- [ ] Provenance metadata records `source = asset_preset` without altering the authoring path.
