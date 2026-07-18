"""Appearance ticket 06: CityGML 2 non-streaming polygon-level appearance
resolution.

Exercises shared/semantic_appearance.py's resolver as wired into
io_v2/reader/materials.py's apply_materials_uvs()/io_v2/reader/importer.py's
import_citygml2_into_blender() against the ticket-03 v2 fixtures, for the
non-streaming path only (streaming is ticket 07). Mirrors
test_appearance04_citygml3_nonstreaming.py's scenarios so the two schema
versions' coverage can't drift apart.

Usage:
    SP=/tmp/cgml-appearance-06
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_appearance06_citygml2_nonstreaming.py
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


def fresh_import(gml, import_appearance=True, use_semantic_objects=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=str(gml), import_appearance=import_appearance)
    assert res == {'FINISHED'}, f"import failed for {gml}: {res}"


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


def diagnostics():
    from citygml_importer_exporter.io_v2.reader import importer as importer_mod
    return importer_mod._IMPORT_CONTEXT.get("appearance_diagnostics", {})


def load_palette():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "semantic_appearance_expected", REPO_ROOT / "shared" / "semantic_appearance.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["semantic_appearance_expected"] = mod
    spec.loader.exec_module(mod)
    return mod


PALETTE = load_palette().SEMANTIC_PALETTE


def expect_fallback(gml_id, semantic_type, msg_prefix):
    obj, poly, mat = find_poly_by_gml_id(gml_id)
    check(mat is not None, f"{msg_prefix}: polygon {gml_id} found")
    if mat is None:
        return
    expected = PALETTE[semantic_type].color
    check(
        close(tuple(mat.diffuse_color), expected),
        f"{msg_prefix}: {gml_id} diffuse_color == {semantic_type} palette",
    )
    check(
        close(bsdf_base_color(mat), expected),
        f"{msg_prefix}: {gml_id} BSDF Base Color == {semantic_type} palette",
    )


def expect_color(gml_id, expected_rgb, msg_prefix):
    obj, poly, mat = find_poly_by_gml_id(gml_id)
    check(mat is not None, f"{msg_prefix}: polygon {gml_id} found")
    if mat is None:
        return
    check(
        close(tuple(mat.diffuse_color), expected_rgb),
        f"{msg_prefix}: {gml_id} diffuse_color == source color {expected_rgb}",
    )
    check(
        close(bsdf_base_color(mat), expected_rgb),
        f"{msg_prefix}: {gml_id} BSDF Base Color == source color {expected_rgb}",
    )


def required_metadata_present(gml_id, msg_prefix, expect_installation=False):
    obj, poly, mat = find_poly_by_gml_id(gml_id)
    if mat is None:
        check(False, f"{msg_prefix}: polygon {gml_id} found for metadata check")
        return
    check("gml_polygon_id" in mat.keys(), f"{msg_prefix}: {gml_id} has gml_polygon_id")
    check("gml_ring_id" in mat.keys(), f"{msg_prefix}: {gml_id} has gml_ring_id")
    check("con_surface_id" in mat.keys() or expect_installation, f"{msg_prefix}: {gml_id} has con_surface_id")
    check(
        ("SurfaceTyp" in mat.keys()) and ("surface_type" in mat.keys()),
        f"{msg_prefix}: {gml_id} has SurfaceTyp/surface_type",
    )


def fallback_does_not_require_uv(gml_id, msg_prefix):
    """Appearance ticket 06 AC: fallback assignment must not require UV
    coordinates. ``cgml3_uv_start``/``cgml3_uv_sign`` are only ever written
    when a ptex/gtex UV source was actually applied to a ring - their absence
    on a correctly fallback-colored polygon's material is direct evidence the
    color came from the resolver, not from any UV-dependent code path."""
    obj, poly, mat = find_poly_by_gml_id(gml_id)
    check(mat is not None, f"{msg_prefix}: polygon {gml_id} found for UV-independence check")
    if mat is None:
        return
    check(
        "cgml3_uv_start" not in mat.keys() and "cgml3_uv_sign" not in mat.keys(),
        f"{msg_prefix}: {gml_id} fallback color applied with no UV data recorded on its material",
    )


# ---------------------------------------------------------------------------
# 1. No appearance, all 8 classes (MixedLoD fixture) - LoD must not affect color
# ---------------------------------------------------------------------------
print("\n=== Scenario 1: no appearance, all 8 classes, LoD-independence ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML2.gml")

expect_fallback("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V2", "WallSurface", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_WALL_LOD3_POLY_V2", "WallSurface", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_ROOF_LOD2_POLY_V2", "RoofSurface", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_ROOF_LOD3_POLY_V2", "RoofSurface", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_GROUND_POLY_V2", "GroundSurface", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_WINDOW_POLY_V2", "Window", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_DOOR_POLY_V2", "Door", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_INST_GENERIC_LOD2_POLY_V2", "BuildingInstallation", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_INST_GENERIC_LOD3_POLY_V2", "BuildingInstallation", "S1")
expect_fallback("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V2", "Balcony", "S1 (class=5010)")
expect_fallback("SEMHIER_APP_MIXEDLOD_CHIMNEY_POLY_V2", "Chimney", "S1 (function=5030)")

required_metadata_present("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V2", "S1")
required_metadata_present("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V2", "S1", expect_installation=True)
required_metadata_present("SEMHIER_APP_MIXEDLOD_CHIMNEY_POLY_V2", "S1", expect_installation=True)

# None of this fixture's polygons carry any app: appearance data at all, so
# every fallback color above was necessarily computed with zero UV input -
# pin that down explicitly for a representative surface and an installation.
fallback_does_not_require_uv("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V2", "S1")
fallback_does_not_require_uv("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V2", "S1")

diag = diagnostics()
check(diag.get("semantic_fallback_used") == 11, f"S1: diagnostics semantic_fallback_used == 11 (got {diag.get('semantic_fallback_used')})")
check(diag.get("source_textures_used") == 0, "S1: diagnostics source_textures_used == 0")
check(diag.get("source_materials_used") == 0, "S1: diagnostics source_materials_used == 0")
check(diag.get("unknown_installation_subtypes") == 0, "S1: diagnostics unknown_installation_subtypes == 0")

# use_semantic_objects on vs off must yield identical polygon colors
fresh_import(
    FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML2.gml",
    use_semantic_objects=True,
)
expect_fallback("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V2", "WallSurface", "S1 (semantic_objects=ON)")
expect_fallback("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V2", "Balcony", "S1 (semantic_objects=ON)")
expect_fallback("SEMHIER_APP_MIXEDLOD_CHIMNEY_POLY_V2", "Chimney", "S1 (semantic_objects=ON)")

# ---------------------------------------------------------------------------
# 1b. The literal fixture named in this ticket's acceptance criteria
# (SemanticHierarchy_Appearance_LoD3_CityGML2.gml). It predates the ticket-03
# MixedLoD fixture and isn't actually a "no appearance, all 8 classes" file -
# it has 3 classes (Wall/Window/Balcony) and X3DMaterial data for Window and
# Balcony - but the AC names this exact file, so exercise it directly rather
# than relying solely on MixedLoD's equivalent coverage.
# ---------------------------------------------------------------------------
print("\n=== Scenario 1b: the AC-named LoD3_CityGML2 fixture, directly ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_LoD3_CityGML2.gml")
expect_fallback("SEMHIER_APP_WALL_POLY_V2", "WallSurface", "S1b (wall has no appearance)")
expect_color("SEMHIER_APP_WINDOW_POLY_V2", (0.1, 0.2, 0.8), "S1b (window has X3DMaterial)")
expect_color("SEMHIER_APP_BALCONY_POLY_V2", (0.8, 0.6, 0.1), "S1b (balcony has X3DMaterial, class=5010)")

# ---------------------------------------------------------------------------
# 2. Partial appearance within one object
# ---------------------------------------------------------------------------
print("\n=== Scenario 2: partial appearance within one object ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_PartialAppearance_LoD3_CityGML2.gml")

expect_color("SEMHIER_APP_PARTIAL_WALL_A_POLY_V2", (0.2, 0.5, 0.8), "S2 (styled sibling)")
expect_fallback("SEMHIER_APP_PARTIAL_WALL_B_POLY_V2", "WallSurface", "S2 (unstyled sibling)")
expect_fallback("SEMHIER_APP_PARTIAL_ROOF_B_POLY_V2", "RoofSurface", "S2 (unstyled sibling, roof)")
expect_fallback("SEMHIER_APP_PARTIAL_WINDOW_POLY_V2", "Window", "S2")
expect_fallback("SEMHIER_APP_PARTIAL_DOOR_POLY_V2", "Door", "S2")
expect_fallback("SEMHIER_APP_PARTIAL_GROUND_POLY_V2", "GroundSurface", "S2")
expect_fallback("SEMHIER_APP_PARTIAL_INST_GENERIC_POLY_V2", "BuildingInstallation", "S2")
expect_fallback("SEMHIER_APP_PARTIAL_BALCONY_POLY_V2", "Balcony", "S2")
expect_fallback("SEMHIER_APP_PARTIAL_CHIMNEY_POLY_V2", "Chimney", "S2")

# ROOF_A has a valid ParameterizedTexture - it should NOT be palette-colored.
obj, poly, mat = find_poly_by_gml_id("SEMHIER_APP_PARTIAL_ROOF_A_POLY_V2")
check(mat is not None, "S2: ROOF_A polygon found")
if mat is not None:
    check(
        not close(tuple(mat.diffuse_color), PALETTE["RoofSurface"].color),
        "S2: ROOF_A (textured) not palette-colored",
    )

diag = diagnostics()
check(diag.get("source_materials_used") == 1, f"S2: source_materials_used == 1 (got {diag.get('source_materials_used')})")
check(diag.get("source_textures_used") == 1, f"S2: source_textures_used == 1 (got {diag.get('source_textures_used')})")
check(diag.get("semantic_fallback_used") == 8, f"S2: semantic_fallback_used == 8 (got {diag.get('semantic_fallback_used')})")

# ---------------------------------------------------------------------------
# 3. Broken texture, valid material -> material wins, not fallback
# ---------------------------------------------------------------------------
print("\n=== Scenario 3: broken texture falls through to valid material ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_TextureFallback_LoD3_CityGML2.gml")

expect_color("SEMHIER_APP_TEXFB_WALL_POLY_V2", (0.6, 0.4, 0.3), "S3 (wall: broken texture + valid material)")
expect_color("SEMHIER_APP_TEXFB_BALCONY_POLY_V2", (0.8, 0.6, 0.1), "S3 (balcony: broken texture + valid material)")
expect_fallback("SEMHIER_APP_TEXFB_ROOF_POLY_V2", "RoofSurface", "S3 (plain baseline)")
expect_fallback("SEMHIER_APP_TEXFB_GROUND_POLY_V2", "GroundSurface", "S3 (plain baseline)")
expect_fallback("SEMHIER_APP_TEXFB_WINDOW_POLY_V2", "Window", "S3 (plain baseline)")
expect_fallback("SEMHIER_APP_TEXFB_DOOR_POLY_V2", "Door", "S3 (plain baseline)")
expect_fallback("SEMHIER_APP_TEXFB_INST_GENERIC_POLY_V2", "BuildingInstallation", "S3 (plain baseline)")
expect_fallback("SEMHIER_APP_TEXFB_CHIMNEY_POLY_V2", "Chimney", "S3 (plain baseline)")

diag = diagnostics()
check(diag.get("source_materials_used") == 2, f"S3: source_materials_used == 2 (got {diag.get('source_materials_used')})")
check(diag.get("missing_invalid_appearance") == 0, f"S3: missing_invalid_appearance == 0 (broken texture target still had a valid material fallthrough, not a fallback) (got {diag.get('missing_invalid_appearance')})")

# ---------------------------------------------------------------------------
# 3b. Broken texture, NO fallback material at all -> palette fallback,
# reason "invalid", counted in missing_invalid_appearance, and warned+deduped.
# Synthetic fixture (not one of ticket 03's committed scenarios) written to a
# scratch path just for this counter/warning-dedup check.
# ---------------------------------------------------------------------------
print("\n=== Scenario 3b: broken texture, no material at all -> counted+warned ===")
_scratch_gml = Path(os.environ.get("TMPDIR", "/tmp")) / "appearance06_broken_texture_only.gml"
_scratch_gml.write_text(
    """<?xml version="1.0" encoding="UTF-8"?>
<CityModel
  xmlns="http://www.opengis.net/citygml/2.0"
  xmlns:gml="http://www.opengis.net/gml"
  xmlns:bldg="http://www.opengis.net/citygml/building/2.0"
  xmlns:app="http://www.opengis.net/citygml/appearance/2.0"
  xmlns:xlink="http://www.w3.org/1999/xlink">
  <cityObjectMember>
    <bldg:Building gml:id="SCRATCH_BROKEN_TEX_BUILDING">
      <bldg:boundedBy><bldg:WallSurface gml:id="SCRATCH_BROKEN_TEX_WALL"><bldg:lod3MultiSurface><gml:MultiSurface gml:id="SCRATCH_BROKEN_TEX_WALL_MS"><gml:surfaceMember><gml:Polygon gml:id="SCRATCH_BROKEN_TEX_WALL_POLY"><gml:exterior><gml:LinearRing gml:id="SCRATCH_BROKEN_TEX_WALL_POLY_0_"><gml:posList srsDimension="3">0 0 0 0 1 0 0 1 1 0 0 1 0 0 0</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember></gml:MultiSurface></bldg:lod3MultiSurface></bldg:WallSurface></bldg:boundedBy>
    </bldg:Building>
  </cityObjectMember>
  <app:appearanceMember>
    <app:Appearance gml:id="SCRATCH_BROKEN_TEX_APPEARANCE">
      <app:theme>Default</app:theme>
      <app:surfaceDataMember><app:ParameterizedTexture gml:id="SCRATCH_BROKEN_TEX_TEX"><app:isFront>true</app:isFront><app:imageURI>totally_missing_no_fallback.png</app:imageURI><app:target uri="#SCRATCH_BROKEN_TEX_WALL_POLY"><app:TexCoordList gml:id="SCRATCH_BROKEN_TEX_TEX_TCL"><app:textureCoordinates ring="#SCRATCH_BROKEN_TEX_WALL_POLY_0_">0 0 1 0 1 1 0 1 0 0</app:textureCoordinates></app:TexCoordList></app:target></app:ParameterizedTexture></app:surfaceDataMember>
    </app:Appearance>
  </app:appearanceMember>
</CityModel>
""",
    encoding="utf-8",
)
fresh_import(_scratch_gml)
expect_fallback("SCRATCH_BROKEN_TEX_WALL_POLY", "WallSurface", "S3b (broken texture, no material)")
diag = diagnostics()
check(diag.get("missing_invalid_appearance") == 1, f"S3b: missing_invalid_appearance == 1 (got {diag.get('missing_invalid_appearance')})")
check(len(diag.get("warnings", [])) == 1, f"S3b: exactly one distinct warning recorded (got {diag.get('warnings')})")

# ---------------------------------------------------------------------------
# 3c. X3DMaterial with only emissiveColor (no diffuseColor) still counts as
# a valid source material, per the README's "any of diffuse/emissive/
# specular/transparency" policy (io_v2/reader/appearance.py::parse_x3d_materials
# used to silently drop any X3DMaterial lacking diffuseColor - the same gap
# ticket 04's code review found and fixed in io/reader/appearance.py for v3).
# ---------------------------------------------------------------------------
print("\n=== Scenario 3c: X3DMaterial with only emissiveColor is a valid material ===")
_scratch_gml_emissive = Path(os.environ.get("TMPDIR", "/tmp")) / "appearance06_emissive_only_material.gml"
_scratch_gml_emissive.write_text(
    """<?xml version="1.0" encoding="UTF-8"?>
<CityModel
  xmlns="http://www.opengis.net/citygml/2.0"
  xmlns:gml="http://www.opengis.net/gml"
  xmlns:bldg="http://www.opengis.net/citygml/building/2.0"
  xmlns:app="http://www.opengis.net/citygml/appearance/2.0"
  xmlns:xlink="http://www.w3.org/1999/xlink">
  <cityObjectMember>
    <bldg:Building gml:id="SCRATCH_EMISSIVE_BUILDING">
      <bldg:boundedBy><bldg:WallSurface gml:id="SCRATCH_EMISSIVE_WALL"><bldg:lod3MultiSurface><gml:MultiSurface gml:id="SCRATCH_EMISSIVE_WALL_MS"><gml:surfaceMember><gml:Polygon gml:id="SCRATCH_EMISSIVE_WALL_POLY"><gml:exterior><gml:LinearRing gml:id="SCRATCH_EMISSIVE_WALL_POLY_0_"><gml:posList srsDimension="3">0 0 0 0 1 0 0 1 1 0 0 1 0 0 0</gml:posList></gml:LinearRing></gml:exterior></gml:Polygon></gml:surfaceMember></gml:MultiSurface></bldg:lod3MultiSurface></bldg:WallSurface></bldg:boundedBy>
    </bldg:Building>
  </cityObjectMember>
  <app:appearanceMember>
    <app:Appearance gml:id="SCRATCH_EMISSIVE_APPEARANCE">
      <app:theme>Default</app:theme>
      <app:surfaceDataMember>
        <app:X3DMaterial gml:id="SCRATCH_EMISSIVE_MAT">
          <app:isFront>true</app:isFront>
          <app:emissiveColor>0.3 0.7 0.2</app:emissiveColor>
          <app:target>#SCRATCH_EMISSIVE_WALL_POLY</app:target>
        </app:X3DMaterial>
      </app:surfaceDataMember>
    </app:Appearance>
  </app:appearanceMember>
</CityModel>
""",
    encoding="utf-8",
)
fresh_import(_scratch_gml_emissive)
expect_color("SCRATCH_EMISSIVE_WALL_POLY", (0.3, 0.7, 0.2), "S3c (emissiveColor-only material)")
diag = diagnostics()
check(diag.get("source_materials_used") == 1, f"S3c: source_materials_used == 1 (got {diag.get('source_materials_used')})")
check(diag.get("semantic_fallback_used") == 0, f"S3c: semantic_fallback_used == 0, not dropped to fallback (got {diag.get('semantic_fallback_used')})")

# ---------------------------------------------------------------------------
# 4. Balcony/Chimney via class/function/usage/codelist
# ---------------------------------------------------------------------------
print("\n=== Scenario 4: installation subtype resolution ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_InstallationSubtype_LoD3_CityGML2.gml")

expect_fallback("SEMHIER_APP_SUBTYPE_CLASS_BALCONY_POLY_V2", "Balcony", "S4 (class=5010)")
expect_fallback("SEMHIER_APP_SUBTYPE_FUNCTION_CHIMNEY_POLY_V2", "Chimney", "S4 (function=5030)")
expect_fallback("SEMHIER_APP_SUBTYPE_USAGE_LOGGIA_POLY_V2", "Balcony", "S4 (usage=5020, Loggia synonym)")
expect_fallback("SEMHIER_APP_SUBTYPE_USAGE_CHIMNEY_TEXT_POLY_V2", "Chimney", "S4 (usage=Chimney text)")
expect_fallback("SEMHIER_APP_SUBTYPE_BARE_POLY_V2", "BuildingInstallation", "S4 (bare, no evidence)")

diag = diagnostics()
check(diag.get("unknown_installation_subtypes") == 0, f"S4: unknown_installation_subtypes == 0 (got {diag.get('unknown_installation_subtypes')})")

# ---------------------------------------------------------------------------
# 5. Unknown/unrecognized subtype stays generic, never fabricated
# ---------------------------------------------------------------------------
print("\n=== Scenario 5: unknown installation subtype stays generic ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_UnknownSubtype_LoD3_CityGML2.gml")

expect_fallback("SEMHIER_APP_UNKSUB_UNKNOWN_CODE_POLY_V2", "BuildingInstallation", "S5 (class=9999)")
expect_fallback("SEMHIER_APP_UNKSUB_UNKNOWN_TEXT_POLY_V2", "BuildingInstallation", "S5 (function=Awning)")
expect_fallback("SEMHIER_APP_UNKSUB_RECOGNIZED_UNMAPPED_POLY_V2", "BuildingInstallation", "S5 (class=5060 Antenna)")
expect_fallback("SEMHIER_APP_UNKSUB_NAME_TRAP_POLY_V2", "BuildingInstallation", "S5 (gml:name=Balcony, name-trap)")

diag = diagnostics()
check(diag.get("unknown_installation_subtypes") == 3, f"S5: unknown_installation_subtypes == 3 (got {diag.get('unknown_installation_subtypes')}); name-trap (no class/function/usage) must not count")
values = [v for v, _c in diag.get("unknown_subtype_values", [])]
check("9999" in values, "S5: unknown subtype summary includes '9999'")
check("Awning" in values, "S5: unknown subtype summary includes 'Awning'")
check("5060" in values, "S5: unknown subtype summary includes '5060'")

# ---------------------------------------------------------------------------
# 6. Full appearance -> never regresses to fallback
# ---------------------------------------------------------------------------
print("\n=== Scenario 6: source texture/material preservation (no regression) ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_FullAppearance_LoD3_CityGML2.gml")

diag = diagnostics()
check(diag.get("semantic_fallback_used") == 0, f"S6: semantic_fallback_used == 0 (got {diag.get('semantic_fallback_used')})")
check(diag.get("source_textures_used") == 3, f"S6: source_textures_used == 3 (got {diag.get('source_textures_used')})")
check(diag.get("source_materials_used") == 5, f"S6: source_materials_used == 5 (got {diag.get('source_materials_used')})")

expect_color("SEMHIER_APP_FULL_WINDOW_POLY_V2", (0.1, 0.2, 0.8), "S6")
expect_color("SEMHIER_APP_FULL_DOOR_POLY_V2", (0.5, 0.3, 0.1), "S6")
expect_color("SEMHIER_APP_FULL_GROUND_POLY_V2", (0.4, 0.4, 0.4), "S6")
expect_color("SEMHIER_APP_FULL_INST_GENERIC_POLY_V2", (0.85, 0.5, 0.2), "S6")
expect_color("SEMHIER_APP_FULL_CHIMNEY_POLY_V2", (0.3, 0.2, 0.15), "S6")

# ---------------------------------------------------------------------------
# 7. Disabling Import Appearance forces fallback everywhere
# ---------------------------------------------------------------------------
print("\n=== Scenario 7: Import Appearance disabled forces fallback ===")
fresh_import(
    FIXTURES_DIR / "SemanticHierarchy_Appearance_FullAppearance_LoD3_CityGML2.gml",
    import_appearance=False,
)
expect_fallback("SEMHIER_APP_FULL_WALL_POLY_V2", "WallSurface", "S7 (appearance disabled)")
expect_fallback("SEMHIER_APP_FULL_WINDOW_POLY_V2", "Window", "S7 (appearance disabled)")
expect_fallback("SEMHIER_APP_FULL_BALCONY_POLY_V2", "Balcony", "S7 (appearance disabled)")
diag = diagnostics()
check(diag.get("source_textures_used") == 0, "S7: source_textures_used == 0 when disabled")
check(diag.get("source_materials_used") == 0, "S7: source_materials_used == 0 when disabled")

# ---------------------------------------------------------------------------
# 8. v2/v3 parity (User Story 9) - a real cross-version comparison, not just
# each version separately matching the shared PALETTE constant (which both
# would trivially do since they import the same module). Imports the v3
# MixedLoD fixture first and captures its colors, then re-imports the v2
# MixedLoD fixture (a fresh_import() resets the whole scene) and asserts the
# v2 colors equal the earlier-captured v3 colors directly.
# ---------------------------------------------------------------------------
print("\n=== Scenario 8: CityGML 2 colors match CityGML 3 (schema-version parity) ===")
fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML3.gml")
_v3_wall_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V3")[2]
_v3_balcony_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V3")[2]
_v3_chimney_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_CHIMNEY_POLY_V3")[2]
check(_v3_wall_mat is not None, "S8: v3 wall polygon found (fixture prerequisite)")
check(_v3_balcony_mat is not None, "S8: v3 balcony polygon found (fixture prerequisite)")
check(_v3_chimney_mat is not None, "S8: v3 chimney polygon found (fixture prerequisite)")
_v3_wall_color = tuple(_v3_wall_mat.diffuse_color) if _v3_wall_mat else None
_v3_balcony_color = tuple(_v3_balcony_mat.diffuse_color) if _v3_balcony_mat else None
_v3_chimney_color = tuple(_v3_chimney_mat.diffuse_color) if _v3_chimney_mat else None

fresh_import(FIXTURES_DIR / "SemanticHierarchy_Appearance_MixedLoD_LoD3_CityGML2.gml")
_v2_wall_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_WALL_LOD2_POLY_V2")[2]
_v2_balcony_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_BALCONY_POLY_V2")[2]
_v2_chimney_mat = find_poly_by_gml_id("SEMHIER_APP_MIXEDLOD_CHIMNEY_POLY_V2")[2]
check(_v2_wall_mat is not None and close(tuple(_v2_wall_mat.diffuse_color), _v3_wall_color), "S8: v2 wall color == v3 wall color (cross-version)")
check(_v2_balcony_mat is not None and close(tuple(_v2_balcony_mat.diffuse_color), _v3_balcony_color), "S8: v2 balcony color == v3 balcony color (cross-version)")
check(_v2_chimney_mat is not None and close(tuple(_v2_chimney_mat.diffuse_color), _v3_chimney_color), "S8: v2 chimney color == v3 chimney color (cross-version)")


print("\n=== Summary ===")
if FAILURES:
    print(f"{len(FAILURES)} FAILURE(S):")
    for f in FAILURES:
        print(f" - {f}")
    sys.exit(1)
else:
    print("All checks passed.")
