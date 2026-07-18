"""Appearance ticket 04 follow-up: CityGML 3 streaming import must resolve
Balcony/Chimney BuildingInstallation subtypes to their own palette entries,
not the generic BuildingInstallation color.

Regression covered: deleting the old whole-object fallback mechanism
(_apply_semantic_fallback_material, ADR 0002) also removed its call inside
_import_citygml3_streaming, leaving streaming imports with ZERO
Balcony/Chimney-specific fallback color (worse than before appearance
ticket 04, which at least colored them with the wrong/legacy palette).
_resolve_streaming_installation_verdict() plus its two apply_materials_uvs()
call sites in io/reader/importer.py fix this by resolving the subtype from
the streaming feature element before apply_materials_uvs() runs, mirroring
the non-streaming path's equivalent inline resolution.

Uses appearance ticket 03's InstallationSubtype fixture, forcing the
streaming code path via the same should_use_streaming monkeypatch
scripts/headless/test_ticket08_streaming_parity.py uses (the small fixture
is under the real size threshold).

Usage:
    SP=/tmp/cgml-appearance-streaming-subtype
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_appearance_streaming_installation_subtype.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"
REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "test_files" / "Building" / "SemanticHierarchy_Appearance_InstallationSubtype_LoD3_CityGML3.gml"

FAILURES = []


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)
        print(f"FAIL: {msg}")
    else:
        print(f"PASS: {msg}")


def _force_streaming():
    import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def fresh_streaming_import(gml):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = False
    res = bpy.ops.cgml3.import_gml_file(filepath=str(gml))
    assert res == {'FINISHED'}, f"import failed for {gml}: {res}"


def mesh_objects():
    return [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) > 0]


def poly_material(obj, poly):
    if not obj.data.materials:
        return None
    return obj.data.materials[poly.material_index]


def close(a, b, tol=1e-3):
    if a is None or b is None:
        return False
    return all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def find_poly_by_gml_id(gml_id):
    for obj in mesh_objects():
        for poly in obj.data.polygons:
            mat = poly_material(obj, poly)
            if mat is None:
                continue
            if mat.get("gml_polygon_id") == gml_id:
                return obj, poly, mat
    return None, None, None


def load_palette():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "semantic_appearance_expected", REPO_ROOT / "shared" / "semantic_appearance.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["semantic_appearance_expected"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    sa = load_palette()
    balcony_color = sa.SEMANTIC_PALETTE["Balcony"].color
    chimney_color = sa.SEMANTIC_PALETTE["Chimney"].color
    generic_color = sa.SEMANTIC_PALETTE["BuildingInstallation"].color

    fresh_streaming_import(FIXTURE)

    # class=5010 -> Balcony
    _obj, _poly, mat = find_poly_by_gml_id("SEMHIER_APP_SUBTYPE_CLASS_BALCONY_POLY_V3")
    check(mat is not None, "streaming: class-resolved Balcony polygon found")
    if mat is not None:
        check(close(mat.diffuse_color, balcony_color),
              f"streaming: class-resolved Balcony diffuse_color == Balcony palette (got {tuple(mat.diffuse_color)[:3]})")
        check(not close(mat.diffuse_color, generic_color),
              "streaming: class-resolved Balcony must NOT be the generic BuildingInstallation color")

    # function=5030 -> Chimney
    _obj, _poly, mat = find_poly_by_gml_id("SEMHIER_APP_SUBTYPE_FUNCTION_CHIMNEY_POLY_V3")
    check(mat is not None, "streaming: function-resolved Chimney polygon found")
    if mat is not None:
        check(close(mat.diffuse_color, chimney_color),
              f"streaming: function-resolved Chimney diffuse_color == Chimney palette (got {tuple(mat.diffuse_color)[:3]})")
        check(not close(mat.diffuse_color, generic_color),
              "streaming: function-resolved Chimney must NOT be the generic BuildingInstallation color")

    # bare installation, no evidence -> stays generic BuildingInstallation
    _obj, _poly, mat = find_poly_by_gml_id("SEMHIER_APP_SUBTYPE_BARE_POLY_V3")
    check(mat is not None, "streaming: bare (no-evidence) installation polygon found")
    if mat is not None:
        check(close(mat.diffuse_color, generic_color),
              f"streaming: bare installation diffuse_color == generic BuildingInstallation palette (got {tuple(mat.diffuse_color)[:3]})")

    print("\n=== Summary ===")
    if FAILURES:
        for f in FAILURES:
            print(f"  FAIL: {f}")
        print(f"\nRESULT: FAILED ({len(FAILURES)} checks)")
        sys.exit(1)
    print("All checks passed.")


main()
