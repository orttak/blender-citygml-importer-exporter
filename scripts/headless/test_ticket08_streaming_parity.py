"""Ticket 08 checklist, run against the real Blender import+export pipeline.

Imports the Railway LoD3 CityGML3 fixture through the streaming code path
(forced regardless of file size - see _force_streaming() below) with
use_semantic_objects off and on, and asserts every checklist item from
docs/agent/semantic-hierarchy/issues/08-citygml3-streaming-parity.md:
streaming produces the identical Outliner hierarchy and cgml* properties as
the non-streaming path, exports identically, and flag-OFF streaming stays
byte-for-byte what it always was for feature/object coverage.

Usage (see docs/agent/2026-07-16-semantic-hierarchy-investigation.md for
why a private staged scripts dir + a cp313 pyproj/lxml shim are required):

    SP=/tmp/cgml-probe-08
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_ticket08_streaming_parity.py -- \\
      test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml /tmp/out
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"

EXPECTED_SURFACE_COUNTS = {
    "WallSurface": 9,
    "RoofSurface": 3,
    "GroundSurface": 1,
    "WindowSurface": 15,
    "DoorSurface": 6,
}

EXPECTED_BASELINE = {
    "WallSurface": 9,
    "WindowSurface": 15,
    "DoorSurface": 6,
    "BuildingInstallation": 2,
    "Polygon": 186,
    "cityObjectMember": 1,
}

FAILURES = []


def check(condition, message):
    status = "OK" if condition else "FAIL"
    print(f"  [{status}] {message}")
    if not condition:
        FAILURES.append(message)


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _local_name(tag):
    if tag.startswith("{") and "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def counts(path):
    root = ET.parse(path).getroot()
    c = {}
    for elem in root.iter():
        local = _local_name(str(elem.tag))
        c[local] = c.get(local, 0) + 1
    return c


def _force_streaming():
    # import_streaming_threshold_mb has FloatProperty min=1.0, so the small
    # fixture (<1MB) can never cross the size-based threshold through scene
    # settings alone. Patch the decision function itself so the streaming
    # code path runs regardless of file size - this exercises the streaming
    # *code path*, independent of the (separate, untouched) size heuristic
    # that decides when it kicks in for real files.
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def snapshot(objs):
    out = {}
    for o in objs:
        props = {k: str(o[k]) for k in o.keys() if not k.startswith("_") and k != "cgml3_generic_attributes"}
        faces = len(o.data.polygons) if o.type == 'MESH' and o.data else None
        out[o.name] = {
            "type": o.type,
            "parent": o.parent.name if o.parent else None,
            "faces": faces,
            "props": props,
        }
    return out


def fresh_import(gml, use_semantic_objects, streaming):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    if streaming:
        _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=gml)
    assert res == {'FINISHED'}, f"import failed: {res}"
    return list(bpy.data.objects)


def do_export(path):
    res = bpy.ops.cgml3.export_gml_file(filepath=path)
    assert res == {'FINISHED'}, f"export failed: {res}"


def main():
    a = args()
    gml, out_dir = a[0], a[1]
    os.makedirs(out_dir, exist_ok=True)

    # --- 1) hierarchy parity: streaming vs non-streaming, flag off and on ---
    print("\n[test] === CHECK: streaming vs non-streaming hierarchy parity ===")
    for flag in (False, True):
        ns_snap = snapshot(fresh_import(gml, flag, streaming=False))
        s_snap = snapshot(fresh_import(gml, flag, streaming=True))

        check(set(ns_snap) == set(s_snap),
              f"flag={flag}: same object set (streaming-only={set(s_snap)-set(ns_snap)}, "
              f"non-streaming-only={set(ns_snap)-set(s_snap)})")

        mismatches = []
        for name in sorted(set(ns_snap) & set(s_snap)):
            a_, b_ = ns_snap[name], s_snap[name]
            if a_["parent"] != b_["parent"] or a_["faces"] != b_["faces"]:
                mismatches.append(name)
                continue
            # cgml*-prefixed properties must match exactly (feature_type/
            # gml_name are streaming-only extras, not part of the contract).
            a_cgml = {k: v for k, v in a_["props"].items() if k.startswith("cgml")}
            b_cgml = {k: v for k, v in b_["props"].items() if k.startswith("cgml")}
            if a_cgml != b_cgml:
                mismatches.append(name)
        check(not mismatches, f"flag={flag}: parent/faces/cgml* properties match ({mismatches or 'all match'})")

    # --- 2) flag on: streaming produces the exploded hierarchy ---
    print("\n[test] === CHECK: streaming explode object counts (flag on) ===")
    objs = fresh_import(gml, True, streaming=True)
    by_feature = {}
    for o in objs:
        by_feature.setdefault(o.get("cgml3_feature"), []).append(o)
    for feature, expected_count in EXPECTED_SURFACE_COUNTS.items():
        got = len(by_feature.get(feature, []))
        check(got == expected_count, f"{feature}: expected {expected_count}, got {got}")

    building = next(o for o in objs if o.get("cgml3_feature") == "Building")
    check(building.get("cgml_hierarchy_model") == "semantic_objects",
          "Building carries cgml_hierarchy_model=semantic_objects")
    check(building.type == 'MESH' and len(building.data.polygons) == 0,
          "Building's own mesh is emptied once its faces move to child objects")

    installations = by_feature.get("BuildingInstallation", [])
    check(len(installations) == 2 and all(c.parent is building for c in installations),
          "both installations still parent directly to the Building")
    # The fixture's two installations ("Chimney 1"/"Chimney 2") carry only
    # gml:name, no class/function/usage. Under the strict subtype policy
    # (appearance ticket 01) gml:name is never a classification input, so
    # they resolve to generic BuildingInstallation, not Chimney.
    check(all(c.get("cgml_semantic_type") == "BuildingInstallation"
              and c.get("cgml_subtype_origin") == "generic" for c in installations),
          "name-only installations resolve to generic BuildingInstallation (strict policy, appearance ticket 01)")

    # --- 3) flag off: streaming is unchanged (still 3 objects, flat Building) ---
    print("\n[test] === CHECK: streaming flag off stays flat ===")
    objs_off = fresh_import(gml, False, streaming=True)
    check(len(objs_off) == 3, f"flag off: expected 3 objects, got {len(objs_off)}")
    building_off = next(o for o in objs_off if o.get("cgml3_feature") == "Building")
    check(building_off.type == 'MESH' and len(building_off.data.polygons) == 215,
          "flag off: Building stays a flat 215-face mesh")
    check(building_off.get("cgml_hierarchy_model") is None,
          "flag off: cgml_hierarchy_model is not set")

    # --- 4) export after streaming import reproduces the ticket-01 baseline ---
    print("\n[test] === CHECK: export after streaming import reproduces ticket-01 baseline ===")
    fresh_import(gml, True, streaming=True)
    out_path = os.path.join(out_dir, "streaming_semantic.gml")
    do_export(out_path)
    export_counts = counts(out_path)
    for k, expected in EXPECTED_BASELINE.items():
        got = export_counts.get(k, 0)
        check(got == expected, f"export {k}: expected {expected}, got {got}")

    raw_wall = None
    with open(out_path, encoding="utf-8") as f:
        raw_wall = len(re.findall(r"<con:WallSurface\b", f.read()))
    check(raw_wall == EXPECTED_BASELINE["WallSurface"],
          f"no double export: raw <con:WallSurface count == {EXPECTED_BASELINE['WallSurface']} (got {raw_wall})")

    fresh_import(gml, True, streaming=True)
    bpy.context.scene.cgml3.xsd_validate = True
    out_xsd = os.path.join(out_dir, "streaming_semantic_xsd_check.gml")
    xsd_res = bpy.ops.cgml3.export_gml_file(filepath=out_xsd)
    check(xsd_res == {'FINISHED'}, f"streaming semantic-object export validates against the CityGML 3.0 XSD (result={xsd_res})")

    # --- 5) export after streaming import with flag off matches legacy export ---
    print("\n[test] === CHECK: streaming legacy export matches non-streaming legacy export ===")
    fresh_import(gml, False, streaming=False)
    out_ns_legacy = os.path.join(out_dir, "nonstreaming_legacy.gml")
    do_export(out_ns_legacy)
    fresh_import(gml, False, streaming=True)
    out_s_legacy = os.path.join(out_dir, "streaming_legacy.gml")
    do_export(out_s_legacy)
    ns_legacy_counts = counts(out_ns_legacy)
    s_legacy_counts = counts(out_s_legacy)
    for k in EXPECTED_BASELINE:
        check(ns_legacy_counts.get(k, 0) == s_legacy_counts.get(k, 0),
              f"legacy export {k}: non-streaming={ns_legacy_counts.get(k, 0)} streaming={s_legacy_counts.get(k, 0)}")

    if FAILURES:
        print(f"\n[FAIL] ticket 08 checklist NOT satisfied ({len(FAILURES)} failure(s)):")
        for f in FAILURES:
            print(f"  - {f}")
        sys.exit(1)
    print("\n[ALL PASS] ticket 08 checklist satisfied")


main()
