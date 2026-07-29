# 03 — Shared LoD resolution and propagation

**What to build:** Authored facade elements currently carry no LoD at all —
`place_semantic_element` never writes an LoD property, and the exporter falls
back to `"2"` (`io_v2/writer/exporter.py`, `_determine_lod`). Add LoD
resolution to the **shared placement path** (not to any one generator) and
encoding-specific normalization to the exporters.

See `design.md` D8.

Resolution chain — the middle step is load-bearing: neither importer stamps an
object-level LoD, so imported LoD lives on materials
(`io_v2/reader/materials.py:710`, `io/reader/materials.py:855`). Without it,
`object_lod(host)` returns `None` on essentially every imported building and
inheritance never works in practice.

```
object_lod(host)  →  materials of the host  →  3 + visible warning
```

**Blocked by:** —

**Status:** ready-for-agent

- [ ] `place_semantic_element` resolves the host's LoD through the chain above and writes it to the canonical `lod` property only (`cgml3_lod` is left alone — the exporter already treats it as a compatibility fallback).
- [ ] `_infer_lod_from_materials` is promoted to a public `lod_helpers` accessor rather than reached into privately.
- [ ] An absent host LoD warns and defaults to 3. A malformed value also warns (echoing the offending value) and **does not block placement** — `object_lod()`/`read_lod_value()` collapse both cases to `None`, and bad values come from imported third-party data the user cannot fix mid-draw.
- [ ] Exporters normalize per encoding: CityGML 2 accepts 2/3/4 (`Schema/citygml_2/.../building.xsd:141` defines `lod2/3/4Geometry` only); CityGML 3 accepts 0–3 — the shipped `Schema/citygml_3/` tree contains no `lod4*` element. A LoD 4 value is preserved on v2 export and normalized to 3 with a warning on v3 export.
- [ ] The v3 exporter can no longer fabricate a schema-less element name: it builds geometry properties by interpolation (`f"lod{lod}MultiSurface"`, `io/writer/exporter.py:5761` and ~12 siblings), so an unnormalized `lod=4` currently writes a `con:lod4MultiSurface` silently.
- [ ] **Verify the open finding first:** author a Window and a Door on a LoD3 host, export, and assert `lod3*` geometry; repeat on a LoD2 host expecting `lod2*`. If this is broken today, fix it in the shared path — not per element type.
- [ ] Regression covers Window, Door and Balcony through one shared code path.
- [ ] Manual LoD override is **not** added; the N-panel shows a read-only "Target LoD".
