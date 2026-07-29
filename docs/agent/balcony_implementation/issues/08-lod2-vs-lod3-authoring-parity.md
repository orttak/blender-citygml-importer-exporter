# 08 — LoD2-vs-LoD3 authoring parity harness

**What to build:** A fixture-backed harness that answers the question the
CitySmith fixtures were brought in for: **does authoring an element onto the
LoD2 model produce the same semantic structure the LoD3 reference already
has?**

`test_files/Building/CitySmith/` holds the same two buildings at LoD0–LoD3.
`CS1_lod2.gml` and `CS1_lod3.gml` are the same building without and with 25
Windows, which makes the LoD3 file a reference to converge on rather than a
matter of opinion. See that folder's `README.md` for what each pair is good
for.

This ticket is infrastructure: it does not itself change authoring behaviour.
Its value is that every later facade-element ticket gets a real reference to
diff against instead of asserting its own output back to itself.

**Blocked by:** —

**Status:** ready-for-agent

- [ ] A headless harness imports `CS1_lod2.gml`, authors Windows onto its WallSurfaces through `place_semantic_element`, exports, and **structurally diffs** the result against `CS1_lod3.gml`: Window features present under their WallSurface, the geometry property names actually used (`lod3MultiSurface` vs `lod2*`), opening/ring topology, and feature counts.
- [ ] The diff is structural, not textual: gml:ids, coordinate ordering and element ordering must not produce false differences. Real divergences must not be absorbed by an over-tolerant comparison.
- [ ] Divergences are **reported, not asserted away**. The first run is expected to differ; the ticket's deliverable is the harness plus a written record of what differs and which differences are defects vs. legitimate authoring choices.
- [ ] The same harness runs for `CS1_lod3.gml` → import → export → re-import, so authoring parity and round-trip stability are measured with one tool.
- [ ] `CS1_lod3.gml` (installations with **no** `bldg:function`) resolves to generic `BuildingInstallation`, and `CS1_lod3_enhanced.gml` (function `1000`/`1030`) resolves to `Balcony`/`Chimney` — the same fixture pair ticket 01 uses, asserted here as part of the import baseline.
- [ ] `CS*_multiLOD.gml` imports without LoD collision: a Building carrying LoD0–LoD3 geometry keeps them distinct.
- [ ] The two `*.citydoctor.xml` reports are recorded as the known-issues baseline for these fixtures, so a later geometry change can be compared against what was already wrong.

## Note for whoever picks this up

The chimney in `CS1_lod3_enhanced.gml` carries its polygons under
`bldg:boundedBy` **and** references them again from an xlink-only
`lod3Geometry`. Check whether the importer counts that geometry twice before
concluding the authoring path is at fault for any polygon-count difference.
