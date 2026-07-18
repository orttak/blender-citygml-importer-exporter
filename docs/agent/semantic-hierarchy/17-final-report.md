# Ticket 17 — Final report: reconcile CityGML 3 streaming flag-OFF behavior with ticket 08's criterion

**Ticket:** `docs/agent/semantic-hierarchy/issues/17-citygml3-streaming-flag-off-parity.md`
**Branch:** `agent/semantic-hierarchy-14-lod-export-policy` (continued)
**Status:** Done — **option 1 (intended change)** chosen; ticket 08 criterion
reworded with a maintainer rationale; flag-OFF behavior pinned by a new
headless regression.

---

## 1. The discrepancy

Ticket 08 shipped a CityGML 3 streaming path whose **flag-OFF** output differs
from the *old* streaming path in two ways:

1. It stamps `cgml3_feature` on every streamed object (the old path set only a
   `feature_type` property that nothing downstream reads).
2. `io/reader/streaming_import.py::iter_features_streaming` now lists
   `BuildingInstallation`, so Chimneys the old streaming path silently dropped
   are imported.

Ticket 08's acceptance record said *"With the flag OFF, the streaming path is
unchanged from today"*, which those two changes violate as literally written.
Ticket 17 required deciding, on evidence, whether the changed flag-OFF
behavior is intended (option 1: reword the criterion) or a regression (option
2: gate the two behaviors behind `use_semantic_objects`), then making code and
record agree.

## 2. Decision: option 1 (intended change)

The old streaming flag-OFF behavior was a **bug relative to the non-streaming
flag-OFF path**, not a contract. The decisive evidence is that the
non-streaming importer — with the flag OFF — already does both things the
ticket flags:

- **`cgml3_feature` is stamped unconditionally.** `io/reader/importer.py:2770`
  sets `obj["cgml3_feature"] = feat_ln` for every feature; only the *explode*
  (line 2781–2788) is gated on `use_semantic_objects`. The subtype resolver
  and `bldg:`/`con:` attribute enrichment are likewise unconditional.
- **`BuildingInstallation` is imported as its own object.**
  `io/reader/geometry.py::iter_features` yields `BuildingInstallation` as a
  candidate feature regardless of the flag, and `batch_process_geometries`
  excludes its subtree from the parent Building mesh expecting it to be
  extracted separately.

Ticket 08's entire purpose is to make the streaming path produce the same
result as the non-streaming path ("two code paths quietly disagreeing" is the
named failure mode). Option 2 — gating the enrichment and installation import
behind the flag — would make streaming flag-OFF **diverge from non-streaming
flag-OFF**, re-introducing the exact class of silent divergence ticket 08
exists to eliminate. That is self-defeating, so option 1 is correct.

The intended flag-OFF contract is therefore **parity with the non-streaming
flag-OFF path**, not byte-identity with the *old* streaming path. Crucially,
the explode stays flag-gated on both paths (`_enrich_streaming_object`,
`io/reader/importer.py:4110`), so a flag-OFF import still yields the flat
Building mesh with **no** boundary/opening objects — nothing about semantic
explosion leaks into flag-OFF output.

## 3. What changed

Code behavior is **unchanged** — option 1 ratifies the existing ticket 08
implementation. The changes are the record and a regression that pins it:

- **`docs/agent/semantic-hierarchy/issues/08-citygml3-streaming-parity.md`** —
  the flag-OFF criterion is reworded from "unchanged from today" to "matches
  the non-streaming flag-OFF path … and performs no explode", checked off, and
  followed by a dated maintainer note explaining why the old behavior was a
  bug, not a contract.
- **`scripts/headless/test_ticket17_streaming_flag_off_parity.py`** — new
  headless regression that captures streaming import output with
  `use_semantic_objects=False` and pins the intended flag-OFF behavior.

No importer, exporter, or streaming source was modified. The non-streaming
path and all CityGML 2 behavior are untouched (ticket 17 regression
boundaries), and the flag's default (ticket 13) is unchanged.

## 4. The regression test

`test_ticket17_streaming_flag_off_parity.py` imports the Railway LoD3 CityGML 3
fixture through the forced streaming path with the flag OFF and asserts:

1. `cgml3_feature` is stamped on **every** streamed object.
2. Both `BuildingInstallation` Chimneys are imported (old streaming dropped
   them).
3. **No explode**: no `WallSurface`/`RoofSurface`/`GroundSurface`/`WindowSurface`
   /`DoorSurface` objects, the Building stays a flat 215-face mesh, and
   `cgml_hierarchy_model` is unset.
4. The actual contract — streaming flag-OFF produces the **identical object
   set and identical `cgml*` properties** as non-streaming flag-OFF.

`cgml3_generic_attributes` (a nested IDPropertyGroup whose `str()` is a
non-deterministic pointer repr) is excluded from the property comparison, the
same exclusion ticket 08's `snapshot()` makes; its content is covered by the
compared `cgml3_generic_attributes_json` mirror.

### Result

```
[OK] flag OFF: cgml3_feature stamped on every object (all stamped)
[OK] flag OFF: both BuildingInstallation chimneys imported (got 2)
[OK] flag OFF: no explode — no boundary/opening objects (none)
[OK] flag OFF: Building stays a flat 215-face mesh
[OK] flag OFF: cgml_hierarchy_model is not set
[OK] flag OFF: identical object set (streaming-only=set(), non-streaming-only=set())
[OK] flag OFF: identical cgml* properties per object (all match)
[ALL PASS] ticket 17: intended streaming flag-OFF behavior pinned
```

### Ticket 08 regression stays green

`scripts/headless/test_ticket08_streaming_parity.py` — `[ALL PASS] ticket 08
checklist satisfied` (streaming/non-streaming hierarchy parity flag on and
off, explode counts flag on, flat Building flag off, export baseline, XSD
validation, legacy export parity).

## 5. Acceptance criteria

| Criterion | Status |
|---|---|
| Headless test captures flag-OFF streaming output and pins intended behavior | ✅ `test_ticket17_streaming_flag_off_parity.py` |
| Criterion updated with maintainer rationale (option 1) **or** path gated (option 2) | ✅ option 1 — 08 criterion reworded + dated note |
| Report states which option was chosen and why | ✅ this report §2 |
| Existing ticket 08 parity regression remains green | ✅ `[ALL PASS]` |

## 6. Scope notes

- The `feature_type` / `gml_name` properties are streaming-only extras (the
  non-streaming path never sets them). They are additive and not part of the
  parity contract; the test compares only `cgml*`-prefixed properties, so they
  do not count as a divergence. Not changed here.
- The follow-up gaps ticket 08 recorded (BuildingFurniture and
  Bridge/Tunnel Installation likely share the "excluded from parent but never
  extracted" streaming gap; Storey/BuildingPart ordering under streaming
  unverified) are out of scope for ticket 17 and remain open — no fixture
  exercises them.

## 7. Reproduce

```bash
SP=/tmp/cgml-probe-17
mkdir -p "$SP/bscripts/addons"
ln -sfn "$PWD" "$SP/bscripts/addons/citygml_importer_exporter"

BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \
  --python scripts/headless/test_ticket17_streaming_flag_off_parity.py -- \
  test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml

# ticket 08 regression still green:
BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \
  --python scripts/headless/test_ticket08_streaming_parity.py -- \
  test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml "$SP/out"
```
