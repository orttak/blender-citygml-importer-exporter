"""Appearance ticket 08: full validation matrix + export roundtrip certification.

Tickets 04-07 each proved their own import path (CityGML 2/3 x
streaming/non-streaming) in isolation. This is the cross-cutting
certification pass docs/agent/appearance/issues/08-full-matrix-and-roundtrip-
certification.md asks for: every ticket-03 fixture scenario run through all
8 matrix cells (2 schema versions x streaming on/off x use_semantic_objects
on/off), asserting identical polygon colors and diagnostics across every
cell, and that an import -> export roundtrip with no edits preserves each
polygon's export-required metadata (gml_polygon_id, gml_ring_id,
con_surface_id, SurfaceTyp/surface_type, and semantic type) unchanged.

Also covers the two safety guarantees from README User Stories 18-19
(material dedup must never merge two polygons with different export
identities, and must never reclassify an installation/opening) and User
Story 20 (unsupported non-installation classes keep the pre-existing
neutral fallback, no new "unknown" color) - each targeted directly rather
than hoped for transitively.

Usage:
    SP=/tmp/cgml-appearance-08
    mkdir -p $SP/bscripts/addons
    ln -sfn <this-repo> $SP/bscripts/addons/citygml_importer_exporter
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_appearance08_full_matrix_certification.py -- /tmp/cgml-out-08
"""
import itertools
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bpy

ADDON = "citygml_importer_exporter"
REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "test_files" / "Building"
XMLLINT_V2 = REPO_ROOT / "scripts" / "headless" / "xmllint_v2"
XMLLINT_V3 = REPO_ROOT / "scripts" / "headless" / "xmllint_v3"

FAILURES = []


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)
        print(f"FAIL: {msg}")
    else:
        print(f"PASS: {msg}")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# ---------------------------------------------------------------------------
# Import / export helpers
# ---------------------------------------------------------------------------

def _streaming_module(version):
    if version == "3.0":
        import citygml_importer_exporter.io.reader.streaming_import as streaming_mod
    else:
        import citygml_importer_exporter.io_v2.reader.streaming_import as streaming_mod
    return streaming_mod


# bpy.ops.preferences.addon_enable() does NOT re-import the addon's Python
# modules (no importlib.reload), so a should_use_streaming monkeypatch
# applied for one cell would otherwise stay stuck for every later cell in
# the same Blender process - silently turning "streaming=False" cells into
# streaming ones too. Stash each module's real implementation once so every
# cell can be reset to its true state instead of only ever forced on.
_ORIGINAL_SHOULD_USE_STREAMING = {
    version: _streaming_module(version).should_use_streaming for version in ("2.0", "3.0")
}


def _set_streaming_forced(version, forced):
    streaming_mod = _streaming_module(version)
    streaming_mod.should_use_streaming = (
        (lambda *a, **k: True) if forced else _ORIGINAL_SHOULD_USE_STREAMING[version]
    )


def fresh_import(gml, version, *, import_appearance=True, use_semantic_objects=True, streaming=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)
    _set_streaming_forced(version, streaming)
    bpy.context.scene.cgml3.use_semantic_objects = use_semantic_objects
    res = bpy.ops.cgml3.import_gml_file(filepath=str(gml), import_appearance=import_appearance)
    assert res == {'FINISHED'}, (
        f"import failed for {gml} (v{version} streaming={streaming} semantic={use_semantic_objects}): {res}"
    )


def export_gml(path, version):
    res = bpy.ops.cgml3.export_gml_file(filepath=str(path), citygml_version=version)
    assert res == {'FINISHED'}, f"export failed for {path}: {res}"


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


_SUFFIX_RE = re.compile(r"_V[23]$")


def normalize_id(raw_id):
    return _SUFFIX_RE.sub("", raw_id or "")


def snapshot():
    """Per-polygon record keyed by raw ``gml_polygon_id``, covering every
    field this ticket's roundtrip/matrix guarantees care about."""
    data = {}
    for obj in mesh_objects():
        obj_feature = obj.get("cgml3_feature")
        obj_semantic = obj.get("cgml_semantic_type")
        # window-door-upload ticket 02: a flat CityGML 3 non-streaming Window/
        # Door gets a fabricated 4 cm prism + amber Window colour that no
        # other schema-version/streaming/flag combination produces for the
        # same source file - deliberately, not a bug. Flagged so the AC1
        # cross-cell "identical everywhere" comparison below can exclude it.
        obj_synthetic_depth = bool(obj.get("cgml_synthetic_opening_depth"))
        for poly in obj.data.polygons:
            mat = poly_material(obj, poly)
            if mat is None:
                continue
            gid = mat.get("gml_polygon_id")
            if not gid:
                continue
            data[gid] = {
                "color": (tuple(mat.diffuse_color)[:3], (bsdf_base_color(mat) or (None, None, None))[:3]),
                "gml_ring_id": mat.get("gml_ring_id"),
                "con_surface_id": mat.get("con_surface_id"),
                "surface_type": mat.get("SurfaceTyp") or mat.get("surface_type"),
                "object_feature": obj_feature,
                "object_semantic_type": obj_semantic,
                "synthetic_depth": obj_synthetic_depth,
            }
    return data


def diagnostics(version):
    if version == "3.0":
        from citygml_importer_exporter.io.reader import importer as importer_mod
    else:
        from citygml_importer_exporter.io_v2.reader import importer as importer_mod
    return dict(importer_mod._IMPORT_CONTEXT.get("appearance_diagnostics", {}))


DIAG_NUMERIC_KEYS = [
    "source_textures_used",
    "source_materials_used",
    "semantic_fallback_used",
    "missing_invalid_appearance",
    "unknown_installation_subtypes",
]

ROUNDTRIP_FIELDS = ("gml_ring_id", "con_surface_id", "surface_type", "object_feature", "object_semantic_type")


# ---------------------------------------------------------------------------
# Part A: 8-cell matrix (v2/v3 x streaming x use_semantic_objects) across
# every ticket-03 fixture scenario. AC1 (identical colors/diagnostics across
# all 8 cells), AC2 (every fixture through every cell), AC3 (roundtrip
# metadata preservation across all 8 cells).
# ---------------------------------------------------------------------------

SCENARIOS = [
    "MixedLoD",
    "PartialAppearance",
    "TextureFallback",
    "InstallationSubtype",
    "UnknownSubtype",
    "FullAppearance",
]

VERSIONS = ["2.0", "3.0"]
CELLS = list(itertools.product(VERSIONS, (False, True), (True, False)))  # (version, streaming, semantic)


def cell_key(cell):
    version, streaming, semantic = cell
    return f"{version.replace('.', '_')}_{'stream' if streaming else 'dom'}_{'sem' if semantic else 'flat'}"


def fixture_path(scenario, version):
    suffix = "CityGML3" if version == "3.0" else "CityGML2"
    return FIXTURES_DIR / f"SemanticHierarchy_Appearance_{scenario}_LoD3_{suffix}.gml"


def run_matrix(out_dir):
    exported_files = []  # (version, path) for the xmllint pass (Part D)

    for scenario in SCENARIOS:
        cell_data = {}

        for cell in CELLS:
            version, streaming, semantic = cell
            key = cell_key(cell)
            gml = fixture_path(scenario, version)

            fresh_import(gml, version, streaming=streaming, use_semantic_objects=semantic)
            pre = snapshot()
            diag = diagnostics(version)
            check(bool(pre), f"{scenario}/{key}: import produced polygons with gml_polygon_id")

            export_path = out_dir / f"{scenario}_{key}.gml"
            export_gml(export_path, version)
            exported_files.append((version, export_path))

            fresh_import(export_path, version, streaming=streaming, use_semantic_objects=semantic)
            post = snapshot()

            # AC3: import -> export -> reimport preserves every polygon's
            # export-required metadata, keyed by the literal gml_polygon_id
            # (same schema version both sides - no normalization needed).
            missing_ids = set(pre) - set(post)
            check(not missing_ids,
                  f"{scenario}/{key}: roundtrip preserves gml_polygon_id set (missing={sorted(missing_ids)[:5]})")
            field_mismatches = [
                (gid, field, pre[gid][field], post[gid][field])
                for gid in (set(pre) & set(post))
                for field in ROUNDTRIP_FIELDS
                if pre[gid][field] != post[gid][field]
            ]
            check(not field_mismatches,
                  f"{scenario}/{key}: roundtrip preserves gml_ring_id/con_surface_id/surface_type/semantic "
                  f"type unchanged per polygon (mismatches={field_mismatches[:5]})")
            color_mismatches = [
                gid for gid in (set(pre) & set(post))
                if not (close(pre[gid]["color"][0], post[gid]["color"][0])
                        and close(pre[gid]["color"][1], post[gid]["color"][1]))
            ]
            check(not color_mismatches,
                  f"{scenario}/{key}: roundtrip preserves polygon color unchanged (mismatches={color_mismatches[:5]})")

            cell_data[cell] = {"snapshot": pre, "diag": diag}

        # AC1: identical polygon colors across all 8 matrix cells for the
        # same source scenario - normalized ids so CityGML 2 (_V2 suffix)
        # and CityGML 3 (_V3 suffix) polygons of the same fixture compare
        # directly (ticket 03's fixture manifest names them 1:1 apart from
        # that suffix). window-door-upload ticket 02 makes the CityGML 3
        # non-streaming + semantic-objects cell (only) fabricate extra prism
        # polygons and recolor flat Windows amber - excluded here by design,
        # not a gap in the guarantee this AC actually promises.
        # Excluded uniformly from every cell (not just the one where it's
        # flagged) so the id-SET comparison itself stays symmetric - only
        # the 3.0/non-streaming/semantic cell ever marks an id synthetic,
        # but the same id must disappear from all 8 cells' comparison, not
        # just that one, or its presence-vs-absence alone reads as a
        # (spurious) id-set mismatch.
        synthetic_ids = {
            normalize_id(gid)
            for data in cell_data.values()
            for gid, rec in data["snapshot"].items()
            if rec.get("synthetic_depth")
        }
        normalized_per_cell = {
            cell: {
                normalize_id(gid): rec["color"]
                for gid, rec in data["snapshot"].items()
                if normalize_id(gid) not in synthetic_ids
            }
            for cell, data in cell_data.items()
        }
        reference_cell = CELLS[0]
        reference = normalized_per_cell[reference_cell]
        check(bool(reference), f"{scenario}: reference cell {cell_key(reference_cell)} produced normalized polygons")

        color_mismatches = []
        for cell in CELLS[1:]:
            norm = normalized_per_cell[cell]
            if set(norm) != set(reference):
                color_mismatches.append((cell_key(cell), "id-set-mismatch",
                                          sorted(set(norm) ^ set(reference))[:5]))
                continue
            for norm_key in reference:
                if not (close(reference[norm_key][0], norm[norm_key][0])
                        and close(reference[norm_key][1], norm[norm_key][1])):
                    color_mismatches.append((cell_key(cell), norm_key, reference[norm_key], norm[norm_key]))
        check(not color_mismatches,
              f"{scenario}: identical polygon colors across all 8 matrix cells "
              f"(mismatches={color_mismatches[:5]})")

        # Diagnostics counts must also agree across all 8 cells - same
        # source scenario, same per-class breakdown, regardless of schema
        # version/streaming/use_semantic_objects (README User Stories 8-10).
        reference_diag = cell_data[reference_cell]["diag"]
        diag_mismatches = [
            (cell_key(cell), k, reference_diag.get(k), cell_data[cell]["diag"].get(k))
            for cell in CELLS[1:]
            for k in DIAG_NUMERIC_KEYS
            if reference_diag.get(k) != cell_data[cell]["diag"].get(k)
        ]
        check(not diag_mismatches,
              f"{scenario}: diagnostics counts identical across all 8 matrix cells "
              f"(mismatches={diag_mismatches[:5]})")

    return exported_files


# ---------------------------------------------------------------------------
# Part B: material dedup safety (AC4/AC5, README User Story 19).
# ---------------------------------------------------------------------------

def run_dedup_safety():
    # B1: direct proof against the actual name-identity material-creation
    # functions - two polygons given the IDENTICAL visual signature (same
    # color, no texture) but different names (their export identity) must
    # never collapse onto the same material datablock, even though the
    # node-tree TEMPLATE is legitimately shared for speed (README: "Visual-
    # signature-keyed material template caching is permitted as a
    # construction optimization only, never as a substitute for export
    # identity").
    import citygml_importer_exporter.io.reader.materials as mat_v3
    import citygml_importer_exporter.io_v2.reader.materials as mat_v2

    shared_color = (0.788, 0.760, 0.721)  # ~WallSurface palette color

    for label, fn in (
        ("v3 _get_or_create_material_fast", mat_v3._get_or_create_material_fast),
        ("v2 get_or_create_material_by_name", mat_v2.get_or_create_material_by_name),
    ):
        m1 = fn("DEDUP_TEST_POLY_A", None, shared_color)
        m2 = fn("DEDUP_TEST_POLY_B", None, shared_color)
        check(m1 is not m2, f"{label}: two different export identities with the same visual signature "
                             f"get distinct material datablocks (m1.name={m1.name!r} m2.name={m2.name!r})")
        m1["gml_polygon_id"] = "DEDUP_TEST_POLY_A"
        m2["gml_polygon_id"] = "DEDUP_TEST_POLY_B"
        check(m1["gml_polygon_id"] != m2["gml_polygon_id"],
              f"{label}: setting per-polygon metadata on one material never leaks onto the other "
              f"(m1={m1['gml_polygon_id']!r} m2={m2['gml_polygon_id']!r})")
        check(tuple(m1.diffuse_color)[:3] == tuple(m2.diffuse_color)[:3] != (0, 0, 0),
              f"{label}: both materials still carry the shared visual signature "
              f"(m1={tuple(m1.diffuse_color)[:3]} m2={tuple(m2.diffuse_color)[:3]})")

    # B2: end-to-end proof via a real fixture. MixedLoD's generic
    # BuildingInstallation exists at LoD2 and LoD3 as two separate features
    # - same semantic type, hence the same fallback palette color (a real
    # visual-signature collision, not a contrived one), but different
    # gml_polygon_id/con_surface_id. Confirm neither is lost/merged and both
    # keep their own distinct material.
    fresh_import(fixture_path("MixedLoD", "2.0"), "2.0")
    snap = snapshot()
    lod2 = snap.get("SEMHIER_APP_MIXEDLOD_INST_GENERIC_LOD2_POLY_V2")
    lod3 = snap.get("SEMHIER_APP_MIXEDLOD_INST_GENERIC_LOD3_POLY_V2")
    check(lod2 is not None and lod3 is not None,
          f"B2: both LoD2 and LoD3 generic-installation polygons found (lod2={lod2 is not None} lod3={lod3 is not None})")
    if lod2 is not None and lod3 is not None:
        check(close(lod2["color"][0], lod3["color"][0]) and close(lod2["color"][1], lod3["color"][1]),
              f"B2: LoD2/LoD3 generic installations share the same visual signature by construction "
              f"(lod2={lod2['color']} lod3={lod3['color']})")
        check(lod2["con_surface_id"] != lod3["con_surface_id"] and lod2["con_surface_id"] and lod3["con_surface_id"],
              f"B2: LoD2/LoD3 generic installations keep distinct con_surface_id despite the shared color "
              f"(lod2={lod2['con_surface_id']!r} lod3={lod3['con_surface_id']!r})")
        check(lod2["object_semantic_type"] == "BuildingInstallation" == lod3["object_semantic_type"],
              f"B2: neither installation was reclassified by the shared visual signature "
              f"(lod2={lod2['object_semantic_type']!r} lod3={lod3['object_semantic_type']!r})")

    # B3 (AC5): two DIFFERENT BuildingInstallation features that both
    # resolve to the SAME canonical subtype via DIFFERENT resolution rungs
    # (InstallationSubtype fixture: class-resolved Balcony vs usage-code-
    # resolved Balcony) inevitably share a visual signature (same palette
    # color) yet must never bleed into each other's classification or merge
    # export identity.
    fresh_import(fixture_path("InstallationSubtype", "2.0"), "2.0")

    def find_obj(gml_id):
        for obj in bpy.data.objects:
            if obj.get("gml_id") == gml_id:
                return obj
        return None

    class_balcony = find_obj("SEMHIER_APP_SUBTYPE_CLASS_BALCONY_V2")
    usage_balcony = find_obj("SEMHIER_APP_SUBTYPE_USAGE_LOGGIA_V2")
    function_chimney = find_obj("SEMHIER_APP_SUBTYPE_FUNCTION_CHIMNEY_V2")
    usage_chimney = find_obj("SEMHIER_APP_SUBTYPE_USAGE_CHIMNEY_TEXT_V2")

    check(all(o is not None for o in (class_balcony, usage_balcony, function_chimney, usage_chimney)),
          "B3: all four subtype-resolved installations found")
    if class_balcony is not None and usage_balcony is not None:
        check(class_balcony.get("cgml_semantic_type") == "Balcony" == usage_balcony.get("cgml_semantic_type"),
              f"B3: class-resolved and usage-resolved Balcony both keep the Balcony class despite sharing "
              f"a visual signature (class={class_balcony.get('cgml_semantic_type')!r} "
              f"usage={usage_balcony.get('cgml_semantic_type')!r})")
        check(class_balcony.get("cgml_subtype_origin") == "class" and usage_balcony.get("cgml_subtype_origin") == "usage",
              f"B3: origins were not swapped/merged (class_origin={class_balcony.get('cgml_subtype_origin')!r} "
              f"usage_origin={usage_balcony.get('cgml_subtype_origin')!r})")
    if function_chimney is not None and usage_chimney is not None:
        check(function_chimney.get("cgml_semantic_type") == "Chimney" == usage_chimney.get("cgml_semantic_type"),
              f"B3: function-resolved and usage-resolved Chimney both keep the Chimney class despite sharing "
              f"a visual signature (function={function_chimney.get('cgml_semantic_type')!r} "
              f"usage={usage_chimney.get('cgml_semantic_type')!r})")
        check(function_chimney.get("cgml_subtype_origin") == "function" and usage_chimney.get("cgml_subtype_origin") == "usage",
              f"B3: origins were not swapped/merged (function_origin={function_chimney.get('cgml_subtype_origin')!r} "
              f"usage_origin={usage_chimney.get('cgml_subtype_origin')!r})")


# ---------------------------------------------------------------------------
# Part C: unsupported/unrecognized non-installation classes keep the
# existing neutral fallback - no new "unknown" color (AC6, README User
# Story 20).
# ---------------------------------------------------------------------------

def run_unsupported_class_check():
    from citygml_importer_exporter.shared.semantic_appearance import (
        PolygonAppearanceContext,
        resolve_appearance,
    )

    # resolve_appearance() takes no schema-version/streaming/use_semantic_
    # objects parameter at all - it is pure, version-independent policy
    # (shared/semantic_appearance.py's whole purpose). Proving palette_color
    # is None for classes outside the eight therefore holds across the
    # entire matrix by construction, not just for whichever cell happens to
    # call it.
    for unsupported_type in ("ClosureSurface", "InteriorWallSurface", "CeilingSurface", "FloorSurface", "TrafficArea"):
        ctx = PolygonAppearanceContext(semantic_type=unsupported_type)
        resolution = resolve_appearance(ctx)
        check(resolution.kind == "fallback" and resolution.palette_color is None,
              f"C: unsupported class {unsupported_type!r} resolves to fallback with no palette color "
              f"(kind={resolution.kind!r} palette_color={resolution.palette_color!r})")

    # The Blender-material layer's existing neutral default when no
    # palette_color is supplied - same _normalize_rgba(None) both readers
    # already used before this work existed.
    import citygml_importer_exporter.io.reader.materials as mat_v3
    import citygml_importer_exporter.io_v2.reader.materials as mat_v2

    m_v3 = mat_v3._get_or_create_material_fast("UNSUPPORTED_TEST_V3", None, None)
    m_v2 = mat_v2.get_or_create_material_by_name("UNSUPPORTED_TEST_V2", None, None)
    for label, mat in (("v3", m_v3), ("v2", m_v2)):
        check(close(tuple(mat.diffuse_color)[:3], (0.8, 0.8, 0.8)),
              f"C: {label} unsupported-class material keeps the pre-existing neutral grey default "
              f"(got {tuple(mat.diffuse_color)[:3]})")


# ---------------------------------------------------------------------------
# Part D: xmllint --schema validation of the re-exported files (AC7).
# ---------------------------------------------------------------------------

def run_xmllint_validation(exported_files):
    xmllint = shutil.which("xmllint")
    if not xmllint:
        check(False, "xmllint not found on PATH (cannot run real XSD validation)")
        return

    harnesses = {
        "2.0": (XMLLINT_V2 / "wrapper_v2.xsd", XMLLINT_V2 / "catalog.xml"),
        "3.0": (XMLLINT_V3 / "wrapper_v3.xsd", XMLLINT_V3 / "catalog.xml"),
    }
    for version, (wrapper, catalog) in harnesses.items():
        check(wrapper.is_file(), f"D: xmllint wrapper schema present for {version}: {wrapper}")
        check(catalog.is_file(), f"D: xmllint catalog present for {version}: {catalog}")

    for version, path in exported_files:
        wrapper, catalog = harnesses[version]
        cmd = [xmllint, "--noout", "--schema", str(wrapper), str(path)]
        env = dict(os.environ, XML_CATALOG_FILES=str(catalog))
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"[ticket08][xmllint][{path.name}] exit={proc.returncode} stderr={proc.stderr.strip()}")
        check(proc.returncode == 0, f"D: xmllint --schema exit 0 for {path.name} (v{version})")


def main():
    argv = args()
    out_dir = Path(argv[0]) if argv else Path("/tmp/cgml-out-08")
    out_dir.mkdir(parents=True, exist_ok=True)

    print("\n===== Part A: 8-cell matrix + roundtrip metadata preservation =====")
    exported_files = run_matrix(out_dir)

    print("\n===== Part B: material dedup safety =====")
    run_dedup_safety()

    print("\n===== Part C: unsupported-class neutral fallback =====")
    run_unsupported_class_check()

    print("\n===== Part D: xmllint --schema validation of re-exported files =====")
    run_xmllint_validation(exported_files)

    print("\n=== ticket08 summary ===")
    if FAILURES:
        print(f"{len(FAILURES)} FAILURE(S):")
        for f in FAILURES:
            print(f" - {f}")
        sys.exit(1)
    print(f"All checks passed. ({len(exported_files)} exported files certified)")


main()
