"""Ticket 17 — pin the intended CityGML 3 streaming flag-OFF behavior.

Ticket 08 shipped a streaming path whose flag-OFF output differs from the
*old* streaming path: it now stamps ``cgml3_feature`` on every streamed
object and imports ``BuildingInstallation`` (Chimney) features that the old
streaming path silently dropped. Ticket 08's criterion said "with the flag
OFF, the streaming path is unchanged from today", which those two fixes
violate as literally written.

Ticket 17 resolves the discrepancy in favor of **option 1 (intended
change)**: the old streaming flag-OFF behavior was a bug relative to the
*non-streaming* flag-OFF path, not a contract. The non-streaming importer
already stamps ``cgml3_feature`` unconditionally (importer.py, only the
explode is flag-gated) and already yields ``BuildingInstallation`` as its own
object (geometry.py ``iter_features``). Ticket 08 exists to make streaming
match non-streaming; gating those two behaviors behind the flag would
re-introduce the very streaming/non-streaming divergence ticket 08 closed.

So the intended flag-OFF contract is: streaming flag-OFF == non-streaming
flag-OFF (parity), NOT streaming flag-OFF == old streaming flag-OFF. This
test pins that contract:

  1. flag OFF, streaming: ``cgml3_feature`` is stamped on every object.
  2. flag OFF, streaming: both BuildingInstallation chimneys are imported.
  3. flag OFF, streaming: NO explode — the Building stays a flat mesh, no
     WallSurface/RoofSurface/opening child objects, no cgml_hierarchy_model.
  4. flag OFF: streaming and non-streaming produce the identical object set
     and identical cgml* properties (the parity contract, scoped to the
     object set + cgml* props; feature_type/gml_name are streaming-only
     extras and deliberately outside it — see report §6).

Usage (same staged-scripts-dir + cp313 pydeps shim as ticket 08; see
docs/agent/2026-07-16-semantic-hierarchy-investigation.md):

    SP=/tmp/cgml-probe-17
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_ticket17_streaming_flag_off_parity.py -- \\
      test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"

# Objects the explode creates. If the flag is OFF none of these must appear.
EXPLODE_FEATURES = ("WallSurface", "RoofSurface", "GroundSurface",
                    "WindowSurface", "DoorSurface")

FAILURES = []


def check(condition, message):
    status = "OK" if condition else "FAIL"
    print(f"  [{status}] {message}")
    if not condition:
        FAILURES.append(message)


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _force_streaming():
    # import_streaming_threshold_mb has FloatProperty min=1.0, so the small
    # fixture can never cross the size-based threshold via scene settings.
    # Patch the decision itself so the streaming code path runs regardless.
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def fresh_import(gml, use_semantic_objects, streaming):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    if streaming:
        _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=gml)
    assert res == {'FINISHED'}, f"import failed: {res}"
    return list(bpy.data.objects)


def cgml_props(o):
    # cgml3_generic_attributes is a nested IDPropertyGroup whose str() is a
    # non-deterministic pointer repr, not a semantic value — exclude it (its
    # content is mirrored by the compared cgml3_generic_attributes_json
    # string). Same exclusion as ticket 08's snapshot().
    return {k: str(o[k]) for k in o.keys()
            if k.startswith("cgml") and k != "cgml3_generic_attributes"}


def snapshot_cgml(objs):
    # Snapshot to plain dicts NOW — the next fresh_import wipes the scene and
    # invalidates these Object references (StructRNA removed).
    return {o.name: cgml_props(o) for o in objs}


def main():
    a = args()
    gml = a[0]

    print("\n[test] === ticket 17: intended streaming flag-OFF behavior ===")

    objs_off = fresh_import(gml, use_semantic_objects=False, streaming=True)
    by_feature = {}
    for o in objs_off:
        by_feature.setdefault(o.get("cgml3_feature"), []).append(o)

    # 1. cgml3_feature stamped on every streamed object (the property the
    #    exporter and the ticket 07 hierarchy-merge branch both key off).
    unstamped = [o.name for o in objs_off if not o.get("cgml3_feature")]
    check(not unstamped,
          f"flag OFF: cgml3_feature stamped on every object ({unstamped or 'all stamped'})")

    # 2. Both BuildingInstallation chimneys are imported (old streaming
    #    dropped them; non-streaming flag-OFF keeps them).
    chimneys = by_feature.get("BuildingInstallation", [])
    check(len(chimneys) == 2,
          f"flag OFF: both BuildingInstallation chimneys imported (got {len(chimneys)})")

    # 3. No explode with the flag off: flat Building, no boundary/opening
    #    child objects, no hierarchy marker.
    exploded = {f: len(by_feature.get(f, [])) for f in EXPLODE_FEATURES
                if by_feature.get(f)}
    check(not exploded,
          f"flag OFF: no explode — no boundary/opening objects ({exploded or 'none'})")

    building_off = next(o for o in objs_off if o.get("cgml3_feature") == "Building")
    check(building_off.type == 'MESH' and len(building_off.data.polygons) == 215,
          "flag OFF: Building stays a flat 215-face mesh")
    check(building_off.get("cgml_hierarchy_model") is None,
          "flag OFF: cgml_hierarchy_model is not set")

    # 4. The parity contract (object set + cgml* props): streaming flag-OFF ==
    #    non-streaming flag-OFF.
    print("\n[test] === parity: streaming flag-OFF == non-streaming flag-OFF ===")
    ns_by_name = snapshot_cgml(fresh_import(gml, use_semantic_objects=False, streaming=False))
    s_by_name = snapshot_cgml(fresh_import(gml, use_semantic_objects=False, streaming=True))

    check(set(ns_by_name) == set(s_by_name),
          f"flag OFF: identical object set "
          f"(streaming-only={set(s_by_name)-set(ns_by_name)}, "
          f"non-streaming-only={set(ns_by_name)-set(s_by_name)})")

    prop_mismatches = []
    for name in sorted(set(ns_by_name) & set(s_by_name)):
        if ns_by_name[name] != s_by_name[name]:
            prop_mismatches.append(name)
    check(not prop_mismatches,
          f"flag OFF: identical cgml* properties per object "
          f"({prop_mismatches or 'all match'})")

    if FAILURES:
        print(f"\n[FAIL] ticket 17 flag-OFF contract NOT satisfied ({len(FAILURES)} failure(s)):")
        for f in FAILURES:
            print(f"  - {f}")
        sys.exit(1)
    print("\n[ALL PASS] ticket 17: intended streaming flag-OFF behavior pinned")


main()
