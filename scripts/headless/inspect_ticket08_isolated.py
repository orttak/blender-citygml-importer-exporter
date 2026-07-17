"""Isolated repro: single streaming import (flag on) + export, nothing else
in the process beforehand. Used to rule out cross-import state leakage in
the ticket 08 test harness (GEOMETRY_CACHE reuse across repeated imports of
the same fixture in one Blender process).
"""
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"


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
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def main():
    gml, out_dir = args()[0], args()[1]
    os.makedirs(out_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = True
    res = bpy.ops.cgml3.import_gml_file(filepath=gml)
    assert res == {'FINISHED'}, f"import failed: {res}"

    objs = list(bpy.data.objects)
    building = next(o for o in objs if o.get("cgml3_feature") == "Building")
    print(f"[isolated] object_count={len(objs)}")
    print(f"[isolated] building faces={len(building.data.polygons)} cgml_hierarchy_model={building.get('cgml_hierarchy_model')!r}")
    children = [o for o in objs if o.parent is building]
    print(f"[isolated] building children={[c.name for c in children]}")

    out_path = os.path.join(out_dir, "isolated.gml")
    res = bpy.ops.cgml3.export_gml_file(filepath=out_path)
    assert res == {'FINISHED'}, f"export failed: {res}"
    c = counts(out_path)
    print(f"[isolated] export counts: {c}")


main()
