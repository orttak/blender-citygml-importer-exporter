"""Appearance ticket 07: CityGML 2 streaming import must call the ticket 02/04
subtype resolver for BuildingInstallation/IntBuildingInstallation and apply the
identical shared/semantic_appearance.py resolver as the non-streaming path
(ticket 06) - same palette, same per-polygon precedence, same
use_semantic_objects independence, and the same aggregated diagnostics report.

Re-verifies ticket 06's fixture-based scenarios (no-appearance,
partial-appearance, broken-texture-fallback, installation-subtype,
unknown-subtype, full-appearance/preservation) against the CityGML 2
streaming path specifically, forcing the streaming threshold the same way
test_appearance05_citygml3_streaming_parity.py does for CityGML 3 (all
fixtures are well under the real size threshold).

Usage:
    SP=/tmp/cgml-appearance-07
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_appearance07_citygml2_streaming_parity.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"
REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "test_files" / "Building"

FAILURES = []


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)
        print(f"FAIL: {msg}")
    else:
        print(f"PASS: {msg}")


def _force_streaming():
    import citygml_importer_exporter.io_v2.reader.streaming_import as streaming_mod
    streaming_mod.should_use_streaming = lambda *a, **k: True


def fresh_import(gml, *, import_appearance=True, use_semantic_objects=False, streaming=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    if streaming:
        _force_streaming()
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=str(gml), import_appearance=import_appearance)
    assert res == {'FINISHED'}, f"import failed for {gml} (streaming={streaming}): {res}"


def mesh_objects():
    return [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) > 0]


def poly_material(obj, poly):
    if not obj.data.materials:
        return None
    return obj.data.materials[poly.material_index]


def bsdf_base_color(mat):
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            try:
                return tuple(node.inputs["Base Color"].default_value)
            except Exception:
                return None
    return None


def close(a, b, tol=1e-3):
    if a is None or b is None:
        return a is None and b is None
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


def snapshot_colors():
    """Map every polygon (keyed by its gml_polygon_id) to its
    (diffuse_color, BSDF Base Color) tuple, across every mesh object in the
    current scene. Used to diff streaming vs non-streaming imports of the
    same fixture without caring about object/collection layout, which
    legitimately differs between the two paths' unrelated bookkeeping.
    """
    colors = {}
    for obj in mesh_objects():
        for poly in obj.data.polygons:
            mat = poly_material(obj, poly)
            if mat is None:
                continue
            gid = mat.get("gml_polygon_id")
            if not gid:
                continue
            colors[gid] = (tuple(mat.diffuse_color)[:3], (bsdf_base_color(mat) or (None,))[:3])
    return colors


def diagnostics():
    from citygml_importer_exporter.io_v2.reader import importer as importer_mod
    return dict(importer_mod._IMPORT_CONTEXT.get("appearance_diagnostics", {}))


DIAG_NUMERIC_KEYS = [
    "source_textures_used",
    "source_materials_used",
    "semantic_fallback_used",
    "missing_invalid_appearance",
    "unknown_installation_subtypes",
]


def compare_colors(gml, label, *, import_appearance=True, use_semantic_objects=False):
    fresh_import(gml, import_appearance=import_appearance, use_semantic_objects=use_semantic_objects, streaming=False)
    ns_colors = snapshot_colors()
    ns_diag = diagnostics()

    fresh_import(gml, import_appearance=import_appearance, use_semantic_objects=use_semantic_objects, streaming=True)
    s_colors = snapshot_colors()
    s_diag = diagnostics()

    check(bool(ns_colors), f"{label}: non-streaming import produced polygons with gml_polygon_id")
    check(set(ns_colors) == set(s_colors),
          f"{label}: same polygon id set streaming vs non-streaming "
          f"(streaming-only={set(s_colors) - set(ns_colors)}, non-streaming-only={set(ns_colors) - set(s_colors)})")
    mismatches = [gid for gid in (set(ns_colors) & set(s_colors))
                  if not (close(ns_colors[gid][0], s_colors[gid][0]) and close(ns_colors[gid][1], s_colors[gid][1]))]
    check(not mismatches, f"{label}: identical polygon colors streaming vs non-streaming (mismatches={mismatches})")

    diag_mismatches = {k: (ns_diag.get(k), s_diag.get(k)) for k in DIAG_NUMERIC_KEYS if ns_diag.get(k) != s_diag.get(k)}
    check(not diag_mismatches, f"{label}: diagnostics counts match streaming vs non-streaming (mismatches={diag_mismatches})")

    return ns_colors, s_colors, ns_diag, s_diag


# ---------------------------------------------------------------------------
# 1-6: ticket 06's fixture scenarios, re-verified against the streaming path
# ---------------------------------------------------------------------------
print("\n=== Scenario 1: no appearance, all 8 classes, LoD-independence ===")
compare_colors(FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML2.gml", "S1")

print("\n=== Scenario 2: partial appearance within one object ===")
compare_colors(FIXTURES_DIR / "SemanticHierarchy_Appearance_PartialAppearance_LoD3_CityGML2.gml", "S2")

print("\n=== Scenario 3: broken texture falls through to valid material ===")
compare_colors(FIXTURES_DIR / "SemanticHierarchy_Appearance_TextureFallback_LoD3_CityGML2.gml", "S3")

print("\n=== Scenario 4: installation subtype resolution ===")
_, _, _, s4_diag = compare_colors(
    FIXTURES_DIR / "SemanticHierarchy_Appearance_InstallationSubtype_LoD3_CityGML2.gml", "S4"
)
check(s4_diag.get("unknown_installation_subtypes") == 0,
      f"S4 (streaming): unknown_installation_subtypes == 0 (got {s4_diag.get('unknown_installation_subtypes')})")

print("\n=== Scenario 5: unknown installation subtype stays generic ===")
_, _, _, s5_diag = compare_colors(FIXTURES_DIR / "SemanticHierarchy_Appearance_UnknownSubtype_LoD3_CityGML2.gml", "S5")
check(s5_diag.get("unknown_installation_subtypes") == 3,
      f"S5 (streaming): unknown_installation_subtypes == 3 (got {s5_diag.get('unknown_installation_subtypes')}); "
      "name-trap (no class/function/usage) must not count")
s5_values = [v for v, _c in s5_diag.get("unknown_subtype_values", [])]
check("9999" in s5_values, "S5 (streaming): unknown subtype summary includes '9999'")
check("Awning" in s5_values, "S5 (streaming): unknown subtype summary includes 'Awning'")
check("5060" in s5_values, "S5 (streaming): unknown subtype summary includes '5060'")

print("\n=== Scenario 6: source texture/material preservation (no regression) ===")
compare_colors(FIXTURES_DIR / "SemanticHierarchy_Appearance_FullAppearance_LoD3_CityGML2.gml", "S6")

print("\n=== Scenario 7: Import Appearance disabled forces fallback (streaming) ===")
compare_colors(
    FIXTURES_DIR / "SemanticHierarchy_Appearance_FullAppearance_LoD3_CityGML2.gml", "S7",
    import_appearance=False,
)

# ---------------------------------------------------------------------------
# 8: use_semantic_objects on vs off must not change streaming polygon colors,
# AND streaming's flag-on colors must directly match non-streaming's flag-on
# colors (not just transitively via flag-off).
# ---------------------------------------------------------------------------
print("\n=== Scenario 8: use_semantic_objects on/off parity under streaming ===")
_mixedlod = FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML2.gml"

# Direct cross-check: streaming flag=True vs non-streaming flag=True.
compare_colors(_mixedlod, "S8 (flag=True)", use_semantic_objects=True)

fresh_import(_mixedlod, use_semantic_objects=False, streaming=True)
off_colors = snapshot_colors()

fresh_import(_mixedlod, use_semantic_objects=True, streaming=True)
on_colors = snapshot_colors()

check(bool(off_colors), "S8: streaming flag-off import produced polygons with gml_polygon_id")
check(set(off_colors) == set(on_colors),
      f"S8: same polygon id set flag on vs off under streaming "
      f"(on-only={set(on_colors) - set(off_colors)}, off-only={set(off_colors) - set(on_colors)})")
mismatches = [gid for gid in (set(off_colors) & set(on_colors))
              if not (close(off_colors[gid][0], on_colors[gid][0]) and close(off_colors[gid][1], on_colors[gid][1]))]
check(not mismatches, f"S8: identical polygon colors with use_semantic_objects on vs off under streaming (mismatches={mismatches})")

# ---------------------------------------------------------------------------
# 9: this ticket's core narrow bugfix - Balcony/Chimney must not silently
# degrade to generic BuildingInstallation under streaming. Check the
# cgml_semantic_type/cgml_subtype_origin object properties directly (not just
# color), against the MixedLoD fixture's Balcony/Chimney installations.
# ---------------------------------------------------------------------------
print("\n=== Scenario 9: cgml_semantic_type/cgml_subtype_origin set correctly under streaming ===")
fresh_import(_mixedlod, streaming=True)


def find_obj_by_gml_id(gml_id):
    for obj in bpy.data.objects:
        if obj.get("gml_id") == gml_id:
            return obj
    return None


_balcony_obj = find_obj_by_gml_id("SEMHIER_APP_MIXEDLOD_BALCONY_V2")
_chimney_obj = find_obj_by_gml_id("SEMHIER_APP_MIXEDLOD_CHIMNEY_V2")

check(_balcony_obj is not None, "S9: balcony BuildingInstallation object found under streaming")
if _balcony_obj is not None:
    check(_balcony_obj.get("cgml_semantic_type") == "Balcony",
          f"S9: balcony cgml_semantic_type == 'Balcony' (got {_balcony_obj.get('cgml_semantic_type')})")
    check(_balcony_obj.get("cgml_subtype_origin") in ("class", "function", "usage", "name"),
          f"S9: balcony cgml_subtype_origin is a resolved (non-generic) origin (got {_balcony_obj.get('cgml_subtype_origin')})")
    check(_balcony_obj.get("cgml_schema_version") == "2.0",
          f"S9: balcony cgml_schema_version == '2.0' (got {_balcony_obj.get('cgml_schema_version')})")

check(_chimney_obj is not None, "S9: chimney BuildingInstallation object found under streaming")
if _chimney_obj is not None:
    check(_chimney_obj.get("cgml_semantic_type") == "Chimney",
          f"S9: chimney cgml_semantic_type == 'Chimney' (got {_chimney_obj.get('cgml_semantic_type')})")
    check(_chimney_obj.get("cgml_subtype_origin") in ("class", "function", "usage", "name"),
          f"S9: chimney cgml_subtype_origin is a resolved (non-generic) origin (got {_chimney_obj.get('cgml_subtype_origin')})")


print("\n=== Summary ===")
if FAILURES:
    print(f"{len(FAILURES)} FAILURE(S):")
    for f in FAILURES:
        print(f" - {f}")
    sys.exit(1)
else:
    print("All checks passed.")
