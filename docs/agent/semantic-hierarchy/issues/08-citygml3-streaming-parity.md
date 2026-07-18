# 08 — CityGML 3 streaming path produces the same hierarchy

**Parent plan:** `docs/agent/semantic-hierarchy/README.md`

**What to build:** Importing a file through the streaming path gives the identical Outliner hierarchy as the normal path, and exports identically. Which path ran is an implementation detail the user never has to think about.

The streaming importer is a **second, independent code path** and the investigation flags it as *"easy to forget, and it silently produces different results."* That's the failure mode: not a crash, but two code paths quietly disagreeing, where the divergence surfaces later as an unreproducible bug on large files — exactly the files where streaming is used and where diagnosis is hardest.

Ticket 06 recorded what streaming currently does with the flag on. Close that gap here.

Streaming exists for large scenes, so this is also the natural place to answer the plan's open question 3 — **performance at city scale**. ~34 objects per building × thousands of buildings is a real change in scene shape, and the repo already carries `ops/viewport_performance.py` and a `GEOMETRY_CACHE` instancing cache that the explosion may defeat. Measure it and record the number. It doesn't have to be fast to close this ticket, but it must be **known** before ticket 13 flips the default.

**Blocked by:** 06 (the hierarchy to match), 07 (the export behaviour to match).

**Status:** ready-for-agent

- [ ] Streaming import of the Railway v3 fixture yields the same object counts, parent edges and `cgml*` properties as the non-streaming path
- [ ] Exporting after a streaming import reproduces the ticket-01 baseline
- [x] With the flag OFF, the streaming path matches the **non-streaming**
      flag-OFF path (stamps `cgml3_feature`, imports `BuildingInstallation`),
      and performs **no** explode — see the ticket 17 rationale below

> **Ticket 17 maintainer note (2026-07-18) — this criterion was reworded.**
> As originally written ("the streaming path is unchanged from *today*") this
> criterion asked flag-OFF streaming to reproduce the *old streaming* output.
> But the old streaming flag-OFF output was itself a **bug relative to the
> non-streaming flag-OFF path**, which this whole ticket exists to match:
> non-streaming flag-OFF already stamps `cgml3_feature` unconditionally
> (`io/reader/importer.py`; only the *explode* is gated on
> `use_semantic_objects`) and already imports `BuildingInstallation` (Chimney)
> features as their own objects (`io/reader/geometry.py::iter_features`). The
> old streaming path did neither, so it silently *dropped* Chimneys and never
> set the property the exporter keys off. Gating those two fixes behind the
> flag would re-introduce the streaming/non-streaming divergence this ticket
> closes. So the intended flag-OFF contract is **parity with non-streaming**,
> not byte-identity with the old streaming path. The explode stays flag-gated
> on both paths, so a flag-OFF import still produces the flat Building mesh
> with no boundary/opening objects. Pinned by
> `scripts/headless/test_ticket17_streaming_flag_off_parity.py`; full analysis
> in `docs/agent/semantic-hierarchy/17-final-report.md`.
- [ ] A test asserts streaming/non-streaming hierarchy parity, so future divergence fails loudly rather than silently
- [ ] Import time and interactive viewport responsiveness with the flag ON are measured against OFF, on a multi-building scene, and the numbers recorded in the plan's open question 3
- [ ] Any interaction between the explosion and the geometry instancing cache is documented
