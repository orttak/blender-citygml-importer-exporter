# 01 — SIG3D installation codelist migration

**What to build:** Replace the local 5xxx BuildingInstallation codelist in
`shared/semantic_types.py` with the official SIG3D
`BuildingInstallation_function` list (balcony 1000, winter garden 1010, arcade
1020, chimney 1030, tower 1040, column 1050, stairs 1060, others 1070), while
keeping the old codes readable. See ADR 0008.

Today `resolve_semantic_type` recognizes only the local list, so the project's
own reference LoD3 output (`test_files/Building/CitySmith/CS1_lod3_enhanced.gml`, balcony
written as `bldg:function=1000`) imports as a generic `BuildingInstallation`:
the `Balcony` subtype and its amber palette entry are silently lost.

**Blocked by:** —

**Status:** ready-for-agent

- [ ] `INSTALLATION_CLASS_CODES` / `_FUNCTION_` / `_USAGE_` are the eight SIG3D entries; `CANONICAL_TYPE_INSTALLATION_CODE` maps `Balcony → 1000`, `Chimney → 1030`.
- [ ] `5010` / `5020` / `5030` still resolve to their canonical subtype through an explicit **legacy alias table**, kept separate in the source from the active codelist so "what we write" and "what we still read" are visibly distinct.
- [ ] Canonical types with no SIG3D counterpart (`Dormer`, `Antenna`) are written as `1070`; `Loggia` is written as `1000`.
- [ ] The strict policy is untouched: `gen:stringAttribute` and `gml:name` still never decide a subtype. Only the recognized *code* set grows.
- [ ] Importing `test_files/Building/CitySmith/CS1_lod3_enhanced.gml` yields canonical type `Balcony` for the `function=1000` installation (headless assertion).
- [ ] Existing fixtures under `test_files/Building/` are left as-is and now cover the legacy read path; a new fixture covers the SIG3D read path.
- [ ] `docs/agent/semantic-hierarchy/fixtures/03-balcony-chimney-expected-verdicts.md` and `scripts/headless/test_ticket13_roundtrip_matrix.py` are updated to state which path each code exercises.
- [ ] `codeSpace` is **not** invented: the ADR records the canonical URI as pending verification, and no value is written until it is supplied.
