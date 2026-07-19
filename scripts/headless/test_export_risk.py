"""Decisive test: does adding a child mesh under a Building corrupt the export?

Baseline export vs. export with one extra child mesh marked structure_part=semantic_surface.
If polygon counts differ, Strategy A (additive objects) is unsafe as-is.
"""
import os
import re
import sys

# Blender 5.2 ships Python 3.13; the repo's vendored pyproj is cp311, so
# bundled_deps.py rejects it and export dies. Use a cp313 install for this probe.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"


def counts(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read()
    return {
        "bytes": len(t),
        "Polygon": len(re.findall(r"<gml:Polygon", t)),
        "cityObjectMember": len(re.findall(r"cityObjectMember", t)),
        "Building": len(re.findall(r"<bldg:Building[ >]", t)),
        "WallSurface": len(re.findall(r"<con:WallSurface", t)),
        "WindowSurface": len(re.findall(r"<con:WindowSurface", t)),
        "DoorSurface": len(re.findall(r"<con:DoorSurface", t)),
        "BuildingInstallation": len(re.findall(r"<bldg:BuildingInstallation", t)),
    }


def do_export(path):
    bpy.ops.cgml3.export_gml_file(filepath=path)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    gml, out_base, out_mod = a[0], a[1], a[2]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    bpy.ops.cgml3.import_gml_file(filepath=gml)

    print("\n[test] --- BASELINE EXPORT ---")
    do_export(out_base)
    base = counts(out_base)
    for k, v in base.items():
        print(f"  {k}: {v}")

    # Now simulate Strategy A: add a child mesh under the Building
    bld = bpy.data.objects.get("Station KIT/KHH-1")
    print(f"\n[test] adding child mesh under {bld.name!r}")

    me = bpy.data.meshes.new("FakeWallSurface")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    child = bpy.data.objects.new("FakeWallSurface", me)
    child.parent = bld
    child["structure_part"] = "semantic_surface"
    child["cgml3_feature"] = "WallSurface"
    child["gml_id"] = "FAKE_WALL_1"
    bld.users_collection[0].objects.link(child)

    print("[test] --- EXPORT WITH EXTRA CHILD ---")
    do_export(out_mod)
    mod = counts(out_mod)
    for k, v in mod.items():
        print(f"  {k}: {v}")

    print("\n[test] === DIFF (baseline -> with child) ===")
    bad = False
    for k in base:
        if base[k] != mod[k]:
            print(f"  CHANGED {k}: {base[k]} -> {mod[k]}")
            bad = True
    if not bad:
        print("  no differences - additive child objects are export-safe")
    else:
        print("\n  ^^ export output CHANGED => naive additive objects are NOT safe")


main()
