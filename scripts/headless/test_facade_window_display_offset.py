"""Facade-authoring: display cutting preserves opening geometry regression.

Proves the root cause and the fix for the "cut opening still looks grey/filled
in the viewport" bug: a Window fill authored by ``place_semantic_element``
(facade-authoring ticket 01) is created exactly coincident with the wall's
``gml:interior`` ring it fills (``Openings_Cutter.INTERIOR_OFFSET == 0``).
``ops/cut_openings_display.cut_openings_scene`` (ADR 0003's interim, opt-in
display fix) genuinely opens the wall's hole, but until this fix it left that
coincident Window fill flush with the wall plane - the only thing left
occupying the opening, still reading as an opaque, undifferentiated patch.

Uses a synthetic, deliberately convex (rectangular) wall rather than a real
import fixture: ``mathutils.geometry.tessellate_polygon``'s hole-handling is
documented (ADR 0003) as unreliable on *concave* host polygons, a pre-existing,
separate limitation this test must not conflate with the display-offset fix
under test - every real single-exterior-polygon WallSurface in the project's
LoD3 fixtures happens to be a complex, non-convex outline, which is exactly
the confound a "convex wall + one authored window" regression test rules out.

Steps:
  1. Build one convex (rectangular) WallSurface object and author one Window
     on it via ``place_semantic_element``.
  2. Run ``cut_openings_scene`` over the scene.
  3. Root-cause proof (ticket step 1): per-object ray casts show the WALL has a
     genuine hole at the opening centre (no hit) while the WINDOW fill alone
     still has a hittable face there (a hit) - the wall was cut; the visible
     patch is the window's own coincident fill, not a failed cut.
  4. The cut changes only the wall: Window geometry is byte-for-byte unchanged.
  5. Regression proof (ticket step 6): scene-level ray casts confirm the
     opening centre hits the Window while it is visible, and hits nothing at
     all once the Window is hidden (the real hole, unobstructed).
  6. Idempotency: running the cut a second time changes nothing further.

Usage:
    SP=/tmp/cgml-probe-facade-display-offset
    mkdir -p "$SP/bscripts/addons"
    ln -sfn "$PWD" "$SP/bscripts/addons/citygml_importer_exporter"
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_facade_window_display_offset.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import bmesh
import bpy
from mathutils import Vector

ADDON = "citygml_importer_exporter"

FAILURES = []


def ok(label):
    print(f"[PASS] {label}")


def check(label, condition, detail=""):
    if condition:
        ok(label)
    else:
        msg = f"[FAIL] {label}" + (f" - {detail}" if detail else "")
        print(msg)
        FAILURES.append(msg)


def fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module=ADDON)


def build_convex_wall():
    """A 4m x 3m rectangular WallSurface in the XZ plane, outward normal -Y,
    in a "CITYGML3"-named collection (``detect_citygml_version_for_object``
    resolves the schema version from the containing collection's name)."""
    mesh = bpy.data.meshes.new("TestWall")
    bm = bmesh.new()
    v0 = bm.verts.new((0.0, 0.0, 0.0))
    v1 = bm.verts.new((4.0, 0.0, 0.0))
    v2 = bm.verts.new((4.0, 0.0, 3.0))
    v3 = bm.verts.new((0.0, 0.0, 3.0))
    bm.faces.new((v0, v1, v2, v3))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("TestWallMat")
    mat["SurfaceTyp"] = "WallSurface"
    mat["surface_type"] = "WallSurface"
    mesh.materials.append(mat)

    wall = bpy.data.objects.new("TestWall", mesh)
    wall["cgml3_feature"] = "WallSurface"
    wall["gml_id"] = "ID_TEST_WALL_1"
    wall["cgml_schema_version"] = "3.0"

    coll = bpy.data.collections.get("CITYGML3_TEST") or bpy.data.collections.new("CITYGML3_TEST")
    if coll.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(coll)
    coll.objects.link(wall)
    building = bpy.data.objects.new("TestBuilding", None)
    building["cgml3_feature"] = "Building"
    coll.objects.link(building)
    wall.parent = building
    return wall


def build_surface_context(wall, face_index):
    """Minimal inline resolver (mirrors test_facade01_placement_kernel.py)."""
    from citygml_importer_exporter.shared.facade_placement import SurfaceContext

    mesh = wall.data
    poly = mesh.polygons[face_index]
    mw = wall.matrix_world
    wps = [mw @ mesh.vertices[vi].co.copy() for vi in poly.vertices]
    n = (mw.to_3x3() @ poly.normal).normalized()
    v0 = wps[0]
    axis_u = (wps[1] - v0).normalized()
    axis_v = n.cross(axis_u).normalized()
    us = [(wp - v0).dot(axis_u) for wp in wps]
    vs = [(wp - v0).dot(axis_v) for wp in wps]
    min_u, min_v = min(us), min(vs)
    origin = v0 + axis_u * min_u + axis_v * min_v
    width = max(us) - min_u
    height = max(vs) - min_v

    return SurfaceContext(
        object_name=wall.name,
        semantic_id=str(wall.get("gml_id") or ""),
        semantic_type="WallSurface",
        building_id="",
        face_indices=[face_index],
        origin_world=origin,
        normal_world=n,
        horizontal_axis_world=axis_u,
        vertical_axis_world=axis_v,
        width=width,
        height=height,
    )


def _newell_normal(world_verts):
    n = Vector((0.0, 0.0, 0.0))
    m = len(world_verts)
    for i in range(m):
        a, b = world_verts[i], world_verts[(i + 1) % m]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n.normalized()


def _world_verts(obj):
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def main():
    fresh_scene()
    wall = build_convex_wall()
    ctx = build_surface_context(wall, 0)

    from citygml_importer_exporter.shared.facade_placement import (
        place_semantic_element,
        FacadeElementDefinition,
        PlacementRequest,
    )
    from citygml_importer_exporter.ops.cut_openings_display import cut_openings_scene, DISPLAY_CUT_FLAG, _cut_targets

    definition = FacadeElementDefinition(semantic_type="Window", width=0.8, height=0.8)
    placement = PlacementRequest(position_uv=(0.5, 0.5), source="manual_draw")
    fill = place_semantic_element(definition, ctx, placement)

    glass = fill.data.materials[0]
    bsdf = next(node for node in glass.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    actual_window_color = glass.diffuse_color
    check(
        "an authored Window has a dedicated, warm amber semi-transparent glass material",
        glass.name.startswith("CGML_Authored_Window_Glass")
        and abs(actual_window_color[0] - 0.85) < 1e-6
        and abs(actual_window_color[1] - 0.55) < 1e-6
        and abs(actual_window_color[2] - 0.20) < 1e-6
        and abs(actual_window_color[3] - 0.65) < 1e-6
        and not glass.use_backface_culling,
        f"material={glass.name} rgba={tuple(actual_window_color)}",
    )
    transmission = bsdf.inputs.get("Transmission Weight") or bsdf.inputs.get("Transmission")
    emission = bsdf.inputs.get("Emission Strength")
    check(
        "authored Window glass has low roughness, transmission, and a small emission readability lift",
        abs(bsdf.inputs["Roughness"].default_value - 0.15) < 1e-6
        and transmission is not None and abs(transmission.default_value - 0.20) < 1e-6
        and abs(bsdf.inputs["IOR"].default_value - 1.45) < 1e-6
        and emission is not None and abs(emission.default_value - 0.08) < 1e-6,
    )

    # Selecting only a Window must still resolve its complete Building scope:
    # the wall exterior and interior ring can be separate objects, and a
    # literal one-Window target would therefore make the operator cut nothing.
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    fill.select_set(True)
    bpy.context.view_layer.objects.active = fill
    selected_targets = _cut_targets(bpy.context)
    check(
        "selecting only a Window expands Cut Openings targets to its wall",
        wall in selected_targets and fill in selected_targets,
    )

    pre_verts = _world_verts(fill)
    pre_normal = _newell_normal(pre_verts)
    opening_centre = sum(pre_verts, Vector()) / len(pre_verts)

    # Before display cutting, the outward prism cap must be the first scene
    # hit both frontally and obliquely. This is the headless geometry analogue
    # of Material Preview readability; the glass shader above supplies the
    # contrast/alpha policy.
    def scene_hit(origin, direction):
        bpy.context.view_layer.update()
        return bpy.context.scene.ray_cast(
            bpy.context.evaluated_depsgraph_get(), origin, direction.normalized(), distance=10.0
        )

    front_hit = scene_hit(opening_centre + pre_normal * 5.0, -pre_normal)
    oblique_origin = opening_centre + pre_normal * 5.0 + ctx.horizontal_axis_world * 0.4
    oblique_hit = scene_hit(oblique_origin, opening_centre - oblique_origin)
    check("before display cut, the glass is the visible frontal scene surface",
          front_hit[0] and front_hit[4] is fill,
          f"hit={front_hit[4].name if front_hit[0] else None}")
    check("before display cut, the glass remains the visible oblique scene surface",
          oblique_hit[0] and oblique_hit[4] is fill,
          f"hit={oblique_hit[4].name if oblique_hit[0] else None}")

    warnings = []
    targets = [o for o in bpy.data.objects if o.type == 'MESH']
    cut, skipped, failed, touched = cut_openings_scene(targets, warnings.append)

    print(f"[info] cut={cut} skipped={skipped} failed={failed}")
    for w in warnings:
        print(f"[warn] {w}")
    check("cut_openings_scene cut exactly the one authored wall hole", cut == 1, f"cut={cut} skipped={skipped} failed={failed}")
    post_verts = _world_verts(fill)
    check(
        "Cut Openings changes only the wall; Window geometry remains unchanged",
        all((post - pre).length < 1e-9 for post, pre in zip(post_verts, pre_verts)),
    )
    check("the wall object is flagged display-cut", bool(wall.get(DISPLAY_CUT_FLAG)))
    check("the Window fill object is not flagged or moved by display cutting", not bool(fill.get(DISPLAY_CUT_FLAG)))

    # --- root-cause proof: per-object ray casts (ticket step 1) ------------
    far_point = opening_centre + pre_normal * 5.0
    direction = -pre_normal

    def local_ray(obj):
        inv = obj.matrix_world.inverted()
        return inv @ far_point, (inv.to_3x3() @ direction).normalized()

    wall_origin, wall_dir = local_ray(wall)
    wall_hit, *_ = wall.ray_cast(wall_origin, wall_dir, distance=10.0)
    check("post-cut: the WALL alone has a genuine hole at the opening centre (no hit)", not wall_hit)

    fill_origin, fill_dir = local_ray(fill)
    fill_hit, *_ = fill.ray_cast(fill_origin, fill_dir, distance=10.0)
    check("post-cut: the WINDOW fill alone still has a hittable face there (the glass)", fill_hit)

    # --- regression proof: scene-level visibility behaviour (ticket step 6) -
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    scene = bpy.context.scene

    hit, loc, nrm, idx, hit_obj, hit_mat = scene.ray_cast(deps, far_point, direction, distance=10.0)
    check(
        "with the Window visible, a scene ray cast through the opening hits the Window",
        hit and hit_obj is not None and hit_obj.name == fill.name,
        f"hit={hit} obj={hit_obj.name if hit_obj else None}",
    )
    oblique_after = scene_hit(oblique_origin, opening_centre - oblique_origin)
    check("after display cut, the glass remains the visible oblique scene surface",
          oblique_after[0] and oblique_after[4] is fill,
          f"hit={oblique_after[4].name if oblique_after[0] else None}")

    fill.hide_viewport = True
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    hit2, *_ = scene.ray_cast(deps, far_point, direction, distance=10.0)
    check("with the Window hidden, the scene ray cast now misses entirely (the real hole)", not hit2)
    fill.hide_viewport = False

    # --- idempotency ---------------------------------------------------------
    targets2 = [o for o in bpy.data.objects if o.type == 'MESH']
    cut2, skipped2, failed2, touched2 = cut_openings_scene(targets2, warnings.append)
    check("a second run cuts nothing further (idempotent)", cut2 == 0, f"cut2={cut2}")

    if FAILURES:
        print(f"\n[FAIL] window display-offset fix NOT satisfied ({len(FAILURES)} failure(s)):")
        for m in FAILURES:
            print(f"  {m}")
        sys.exit(1)
    print("\n[ALL PASS] display cut preserves opening geometry")


main()
