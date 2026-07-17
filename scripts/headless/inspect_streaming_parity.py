"""Diagnostic probe (NOT a durable test - see test_ticket08_streaming_parity.py
for the pass/fail checklist): dumps and diffs what the streaming vs
non-streaming CityGML 3 import paths produce for the Railway LoD3 fixture,
with use_semantic_objects on/off. This is the script that found ticket 08's
three streaming bugs (missing cgml3_feature, BuildingInstallation features
silently dropped, the ticket 02/04 subtype resolver never running) by diffing
object/property snapshots between paths - kept for future regressions of the
same shape.

    SP=/tmp/cgml-probe-08
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/inspect_streaming_parity.py -- \\
      test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _force_streaming():
    # FloatProperty min=1.0 on import_streaming_threshold_mb means the
    # small fixture (<1MB) can never cross the size-based streaming
    # threshold through scene settings alone. Patch the decision function
    # itself so the streaming code path runs regardless of file size -
    # this tests the streaming *code path*, independent of the (separate,
    # untouched) size-based heuristic that decides when it kicks in.
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def fresh_import(gml, use_semantic_objects, force_streaming):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    if force_streaming:
        _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=gml)
    assert res == {'FINISHED'}, f"import failed: {res}"
    return list(bpy.data.objects)


def dump(label, objs):
    print(f"\n=== {label}: {len(objs)} objects ===")
    for o in sorted(objs, key=lambda o: o.name):
        props = {k: o[k] for k in o.keys() if not k.startswith("_")}
        faces = len(o.data.polygons) if o.type == 'MESH' and o.data else None
        print(f"  {o.name!r} type={o.type} parent={o.parent.name if o.parent else None} faces={faces} props={props}")


def snapshot(objs):
    out = {}
    for o in objs:
        props = {k: o[k] for k in o.keys() if not k.startswith("_")}
        faces = len(o.data.polygons) if o.type == 'MESH' and o.data else None
        out[o.name] = {
            "type": o.type,
            "parent": o.parent.name if o.parent else None,
            "faces": faces,
            "props": {k: str(v) for k, v in props.items()},
        }
    return out


def diff(label_a, snap_a, label_b, snap_b):
    print(f"\n=== DIFF {label_a} vs {label_b} ===")
    names_a, names_b = set(snap_a), set(snap_b)
    for only in sorted(names_a - names_b):
        print(f"  only in {label_a}: {only!r}")
    for only in sorted(names_b - names_a):
        print(f"  only in {label_b}: {only!r}")
    for name in sorted(names_a & names_b):
        a, b = snap_a[name], snap_b[name]
        if a["parent"] != b["parent"]:
            print(f"  {name!r}: parent differs: {a['parent']!r} vs {b['parent']!r}")
        if a["faces"] != b["faces"]:
            print(f"  {name!r}: faces differ: {a['faces']} vs {b['faces']}")
        keys_a, keys_b = set(a["props"]), set(b["props"])
        for only in sorted(keys_a - keys_b):
            print(f"  {name!r}: prop only in {label_a}: {only}={a['props'][only]!r}")
        for only in sorted(keys_b - keys_a):
            print(f"  {name!r}: prop only in {label_b}: {only}={b['props'][only]!r}")
        for k in sorted(keys_a & keys_b):
            if a["props"][k] != b["props"][k]:
                print(f"  {name!r}: prop {k} differs: {a['props'][k]!r} vs {b['props'][k]!r}")


def main():
    gml = args()[0]

    ns_off = snapshot(fresh_import(gml, False, force_streaming=False))
    ns_on = snapshot(fresh_import(gml, True, force_streaming=False))
    s_off = snapshot(fresh_import(gml, False, force_streaming=True))
    s_on = snapshot(fresh_import(gml, True, force_streaming=True))

    diff("non-streaming flag=OFF", ns_off, "streaming flag=OFF", s_off)
    diff("non-streaming flag=ON", ns_on, "streaming flag=ON", s_on)


main()
