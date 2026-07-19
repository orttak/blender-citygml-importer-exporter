# 12 — Deep-learning client (post-MVP)

**What to build:** The forward-vision integration (ADR 0004 D10). A facade detector
predicts LoD3 elements from imagery and instantiates them through the **same**
service — proving the kernel is a real ML hand-off boundary. The detector is a
**producer of placement proposals only**: per detected element it emits a
`(FacadeElementDefinition, SurfaceContext, PlacementRequest)` tuple (type + target
surface + surface-local UV/size + confidence + optional topology override) and
never generates meshes, ids, rings, or parenting. `place_semantic_element` produces
identical geometry/semantics to a manually drawn or stamped element; only
provenance differs. No separate "ML import" geometry path is ever added.

**Blocked by:** 09 (the headless kernel of ticket 01 is the true technical gate;
sequenced after MVP).

**Status:** ready-for-agent

- [ ] A detector emits per-element `(FacadeElementDefinition, SurfaceContext, PlacementRequest)` proposals with confidence, generating no Blender geometry itself.
- [ ] Proposals are fed to `place_semantic_element` unchanged; a DL Window and a stamped Window are structurally identical after creation.
- [ ] Provenance metadata records `source = deep_learning`, `model_name`, `model_version`, `confidence` without altering the authoring path.
- [ ] Detected elements export valid to CityGML 2.0 and 3.0 and pass the ring/opening sync check.
- [ ] No second geometry-and-semantics authoring path exists — the detector remains a proposal producer.
