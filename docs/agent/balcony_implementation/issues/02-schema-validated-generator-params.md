# 02 — Schema-validated generator params + generator registry

**What to build:** `FacadeElementDefinition` gains a `params` mapping for
generator-specific parameters, plus a registry in which each generator declares
its parameter schema (allowed keys, types, defaults, ranges, enumerations).
Common placement dimensions stay explicit fields — `params` is only for
type-specific values (Balcony: `slab_thickness`, `parapet_type`; later Chimney:
`cap_type`, `flue_count`).

Normalization runs **inside** `place_semantic_element`, because ADR 0004 D7
makes it the sole authoring sink and a caller-side contract could be bypassed
by a batch tool or the future ML client. The same normalizer is exposed
publicly so the F9 panel and JSON presets can preview defaults without
duplicating validation. The registry lives in the generator/strategy layer, never
in the UI layer.

See `design.md` D6.

**Blocked by:** —

**Status:** ready-for-agent

- [ ] `FacadeElementDefinition` has `params: dict[str, object]` and is frozen (nothing in the repository mutates a definition today).
- [ ] **Every existing field default is preserved** — 14 call sites construct `FacadeElementDefinition(semantic_type=…, width=…, height=…)` and rely on them.
- [ ] `door_touches_ground` remains `bool | None = None`; `None` is the AUTO state ADR 0004 D3 depends on.
- [ ] A generator declares a parameter schema; unknown keys, wrong types and out-of-range values are rejected with an actionable message naming the key.
- [ ] `place_semantic_element` normalizes and validates `params` before any geometry is produced; after normalization `params` is immutable.
- [ ] A public normalization helper is available to UI/preset code and shares one implementation with the service.
- [ ] A headless test round-trips a raw params dict → normalized definition → placement, and asserts that a definition bypassing normalization cannot reach a generator.
