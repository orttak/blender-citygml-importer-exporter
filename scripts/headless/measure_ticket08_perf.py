"""Ticket 08 (docs/agent/semantic-hierarchy) open question 3: measure import
time and scene-shape impact of use_semantic_objects at city scale, streaming
vs non-streaming, and record whether the GEOMETRY_CACHE instancing cache
still shares mesh data once the explode is wired into streaming.

--background mode has no viewport, so true interactive frame-rate cannot be
measured here; object/vertex/mesh-datablock counts are used as documented
proxies for viewport load instead (more objects and more unique mesh
datablocks = more draw calls and less benefit from instancing).

Usage:
    python3 scripts/headless/make_multi_building_fixture.py \\
      test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml \\
      /tmp/multi_building_N300.gml 300

    SP=/tmp/cgml-probe-08
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/measure_ticket08_perf.py -- \\
      /tmp/multi_building_N300.gml
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def _set_streaming(force_on):
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    if force_on:
        streaming_mod.should_use_streaming = lambda *a, **k: True
    else:
        streaming_mod.should_use_streaming = lambda *a, **k: False


def run(gml, use_semantic_objects, streaming):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    _set_streaming(streaming)
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects

    t0 = time.time()
    res = bpy.ops.cgml3.import_gml_file(filepath=gml)
    elapsed = time.time() - t0
    assert res == {'FINISHED'}, f"import failed: {res}"

    objs = list(bpy.data.objects)
    mesh_objs = [o for o in objs if o.type == 'MESH']
    mesh_data_ids = {id(o.data) for o in mesh_objs if o.data is not None}
    total_polys = sum(len(o.data.polygons) for o in mesh_objs if o.data is not None)

    return {
        "elapsed_s": round(elapsed, 3),
        "object_count": len(objs),
        "mesh_object_count": len(mesh_objs),
        "unique_mesh_datablocks": len(mesh_data_ids),
        "total_polygons": total_polys,
    }


def main():
    gml = args()[0]
    size_mb = os.path.getsize(gml) / (1024 * 1024)
    print(f"[perf] fixture={gml} size={size_mb:.2f}MB")

    rows = []
    for streaming in (False, True):
        for flag in (False, True):
            label = f"{'streaming' if streaming else 'non-streaming'} / flag={'on' if flag else 'off'}"
            stats = run(gml, flag, streaming)
            rows.append((label, stats))
            print(f"[perf] {label}: {stats}")

    print("\n[perf] === SUMMARY ===")
    for label, stats in rows:
        print(f"  {label:35s} time={stats['elapsed_s']:7.3f}s  objects={stats['object_count']:6d}  "
              f"unique_meshes={stats['unique_mesh_datablocks']:6d}  polys={stats['total_polygons']:7d}")


main()
