# 25 — FZK-Haus LoD3 baseline round-trip halts on the ring/opening guard

**Parent plan:** `docs/agent/semantic-hierarchy/README.md`
**Related:** `docs/adr/0003-lod3-opening-holes-vs-solid-wall-faces.md` (discovered during that investigation)

**Type:** Bug

**Status:** open

## Context

Discovered while validating ADR 0003 (LoD3 opening holes). A **baseline**
import→export of the reference dataset `FZK-Haus-LoD3-KIT-IAI-KHH-B36-V1.gml`
— fresh import, no edits, no display cut — halts export with the ticket-09
guard:

```
CityGML Export FEHLGESCHLAGEN: Building '...' has 11 Window/wall-opening
mismatch(es). Export halted - a Window no longer matches the hole cut for it
in its wall.
```

Repro (headless, Blender 5.2):

```python
bpy.ops.cgml3.import_gml_file(filepath="FZK-Haus-LoD3-KIT-IAI-KHH-B36-V1.gml",
                              import_appearance=True)
bpy.ops.cgml3.export_gml_file(filepath=out, citygml_version='2.0')  # -> RuntimeError
```

## Why it matters

- FZK-Haus is a canonical, standards-conformant LoD3 reference file. A fresh
  import should round-trip. Today it cannot — the exporter is effectively
  broken for at least this class of LoD3 data, independent of any ADR-0003 work.
- The ticket-09 guard (`shared/ring_opening_sync.py` /
  `io_v2/writer/exporter.py::_assert_ring_opening_sync`) pairs a wall's
  `gml:interior` ring **face** to its Window **face** by vertex identity within
  `RING_OPENING_SYNC_TOLERANCE_M` (1 cm). Something about how FZK's 11 windows
  import makes that pairing exceed tolerance on a fresh import.
- This is a likely **input to ADR 0003's D3 (pairing-key) design**: if the
  current vertex-identity pairing already fails on clean reference data, the
  permanent fix's re-anchoring must not inherit the same fragility.

## To investigate

1. Which of the 11 windows desync, and by how much (the guard reports the
   distance vs. the 1 cm tolerance).
2. Whether the mismatch is a real geometric difference in the source (window
   fill surface not vertex-identical to the wall's interior ring) or an
   import-side artifact (welding, transform, ring ordering, closing-vertex
   handling — cf. ticket 09's closing-vertex bug).
3. Whether FZK models the opening as a wall `gml:interior` ring at all, or as a
   recessed reveal where the "hole" and the window fill are legitimately not
   coincident (in which case the guard's coincidence assumption is too strict
   for recessed LoD3 and needs a tolerance/semantics rethink).

## Out of scope

The ADR-0003 display fix (interim operator already shipped; permanent fix
tracked in the ADR). This issue is only about the exporter's baseline
round-trip guard behavior on unedited LoD3 input.
