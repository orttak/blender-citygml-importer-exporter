"""copy-paste-object-behaviour ticket 05 (MVP integration and release
validation).

Ticket 05 is deliberately not new logic - tickets 01-04 (alignment geometry
engine, Draw overlay, Stamp overlay, Align Objects operator) are already each
individually tested (``test_ticket02_alignment_overlay.py``,
``test_ticket03_stamp_overlay.py``, ``test_ticket04_align_objects.py``) and
``shared/alignment_geometry.py`` has its own pure-Python unit suite
(``scripts/tests/unit/test_alignment_geometry.py``). This file instead proves
the one thing none of those did: that the *composition* holds when Align
Objects is run against openings that came from the real, interactive
operators (``cgml.facade_draw`` / ``cgml.semantic_stamp``), not just the
placement kernel called directly - and that Align Objects also behaves
correctly (works, or fails with a clear message) against an *imported*
opening that only has the legacy vertex-identity ring pairing, never an
authored ``cgml_opening_link``.

Checklist covered (docs/agent/copy-paste-object-behavioir_ilkSira/issues/
05-mvp-integration-and-regression.md):

1. "Existing test_facade* headless tests still pass unmodified" - not
   re-asserted here (that's a whole-suite regression run, not a single
   headless script's job); run separately, see this ticket's memory/PR notes
   for the command and results.
2. Two Windows placed via the real ``cgml.facade_draw`` operator, then
   ``cgml.align_objects`` between them - both the opening geometry and the
   wall's own interior ring stay paired afterwards.
3. The same, but the two Windows come from the real ``cgml.semantic_stamp``
   operator (captured-source repeated-click placement) instead.
4. Align Objects against a synthetic "imported" pair: two Windows placed via
   the placement kernel (geometrically identical to an authored pair) with
   their ``cgml_opening_link`` stripped from both the fill objects and the
   wall's ring materials, forcing pairing through the legacy vertex-identity
   fallback (``shared/ring_opening_sync.py`` pass 2) - proving Align Objects
   either works (and re-syncs via that fallback) or fails with a clear,
   specific message, never a silent no-op.

Not automated here (manual-check items, per the ticket's own instruction not
to pad this with brittle tests):

- The overlay's actual GPU/``blf`` look-and-feel while drawing, and how it
  *feels* to click through Draw -> Stamp -> Align Objects in one live
  session - none of this is exercisable in ``--background`` mode (no real
  3D viewport region); ticket 02/03's own headless tests already made the
  same call for the overlay's visual half. Recommend a manual pass in
  Blender: draw two Windows near each other, watch the alignment guides
  update live, then right-click -> Align Objects and confirm the snap feels
  right and the context-menu entry is where you'd expect it.

Usage:
    SP=/tmp/cgml-probe-ticket05
    mkdir -p "$SP/bscripts/addons"
    ln -sfn "$PWD" "$SP/bscripts/addons/citygml_importer_exporter"
    BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \\
      --python scripts/headless/test_ticket05_mvp_integration.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pydeps"))

import addon_utils
import bmesh
import bpy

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


def make_wall(name, verts):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(list(verts), [], [list(range(len(verts)))])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj["cgml3_feature"] = "WallSurface"
    obj["gml_id"] = f"{name}_ID"
    material = bpy.data.materials.new(f"{name}_material")
    material["con_surface_id"] = obj["gml_id"]
    material["gml_polygon_id"] = f"{name}_POLY"
    mesh.materials.append(material)
    return obj


def select_only(*objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def select_face_in_edit_mode(obj, face_index):
    """Select exactly one face and leave ``obj`` in Edit Mode - the same
    headless-reliable pattern ``test_facade03_draw_window_ui.py`` uses."""
    bpy.context.view_layer.objects.active = obj
    for o in bpy.data.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.data.polygons[face_index].select = True
    bpy.ops.object.mode_set(mode='EDIT')


def top_z(obj):
    return max((obj.matrix_world @ v.co).z for v in obj.data.vertices)


def main():
    addon_utils.enable("citygml_importer_exporter", default_set=False)

    from citygml_importer_exporter.shared.align_objects import align_source_to_target
    from citygml_importer_exporter.shared.facade_placement import (
        FacadeElementDefinition,
        PlacementRequest,
        place_semantic_element,
    )
    from citygml_importer_exporter.shared.ring_opening_sync import (
        OPENING_LINK_KEY,
        pairs_for_wall_children,
    )

    # ======================================================================
    # 1. Two Draw-placed Windows -> Align Objects (real cgml.facade_draw +
    #    cgml.align_objects operators, not the kernel called directly).
    # ======================================================================
    draw_wall = make_wall("draw_wall", [(0, 0, 0), (10, 0, 0), (10, 0, 4), (0, 0, 4)])

    select_face_in_edit_mode(draw_wall, 0)
    objs_before = {o.name for o in bpy.data.objects}
    result = bpy.ops.cgml.facade_draw(
        'EXEC_DEFAULT', semantic_type='Window', position_uv=(0.30, 0.50), width=1.0, height=1.0,
    )
    check("Draw Window #1 finishes", result == {'FINISHED'}, str(result))
    draw_source = next((o for o in bpy.data.objects if o.name not in objs_before), None)
    check("Draw Window #1 created a fill object", draw_source is not None)
    bpy.ops.object.mode_set(mode='OBJECT')

    select_face_in_edit_mode(draw_wall, 0)
    objs_before = {o.name for o in bpy.data.objects}
    result = bpy.ops.cgml.facade_draw(
        'EXEC_DEFAULT', semantic_type='Window', position_uv=(0.60, 0.575), width=1.0, height=0.6,
    )
    check("Draw Window #2 finishes", result == {'FINISHED'}, str(result))
    draw_target = next((o for o in bpy.data.objects if o.name not in objs_before), None)
    check("Draw Window #2 created a fill object", draw_target is not None)
    bpy.ops.object.mode_set(mode='OBJECT')

    if draw_source is not None and draw_target is not None:
        check("Draw Window #1 carries an opening link", bool(draw_source.get(OPENING_LINK_KEY)))
        check("Draw Window #2 carries an opening link", bool(draw_target.get(OPENING_LINK_KEY)))

        select_only(draw_source, draw_target)  # target active (Blender's snap-to-active convention)
        check("Align Objects poll() accepts the two Draw-placed openings",
              bpy.ops.cgml.align_objects.poll())

        op_result = bpy.ops.cgml.align_objects('EXEC_DEFAULT')
        check("Align Objects finishes against the Draw-placed pair", op_result == {'FINISHED'}, str(op_result))

        check(
            "Draw pair: source's top edge now matches target's top edge (opening geometry moved)",
            abs(top_z(draw_source) - top_z(draw_target)) < 1e-4,
            f"source top={top_z(draw_source)} target top={top_z(draw_target)}",
        )
        draw_pair = next((p for p in pairs_for_wall_children(draw_wall) if p.opening is draw_source), None)
        check(
            "Draw pair: source's wall ring was found and stayed paired (re-cut in sync)",
            draw_pair is not None and draw_pair.in_sync,
            f"pair={draw_pair}",
        )

    # ======================================================================
    # 2. Two Stamp-placed Windows -> Align Objects (real
    #    cgml.set_semantic_stamp_source + cgml.semantic_stamp +
    #    cgml.align_objects operators).
    # ======================================================================
    stamp_wall = make_wall("stamp_wall", [(-4, 5, 0), (4, 5, 0), (4, 5, 4), (-4, 5, 4)])  # width 8, height 4

    stamp_source_mesh = bpy.data.meshes.new("stamp_source_mesh")
    verts = [
        (-0.5, -0.1, -0.3), (0.5, -0.1, -0.3), (0.5, -0.1, 0.3), (-0.5, -0.1, 0.3),
        (-0.5, 0.1, -0.3), (0.5, 0.1, -0.3), (0.5, 0.1, 0.3), (-0.5, 0.1, 0.3),
    ]
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    stamp_source_mesh.from_pydata(verts, [], faces)
    stamp_source = bpy.data.objects.new("stamp_source_window", stamp_source_mesh)
    bpy.context.scene.collection.objects.link(stamp_source)
    stamp_source["cgml3_feature"] = "Window"
    stamp_source["gml_id"] = "stamp_source_window_ID"
    stamp_source["width"] = 1.0
    stamp_source["height"] = 0.6
    stamp_source_material = bpy.data.materials.new("stamp_source_window_material")
    stamp_source_material["gml_polygon_id"] = "stamp_source_window_POLY"
    stamp_source_mesh.materials.append(stamp_source_material)

    stamp_source.select_set(True)
    bpy.context.view_layer.objects.active = stamp_source
    check("set_semantic_stamp_source captures the source Window",
          bpy.ops.cgml.set_semantic_stamp_source() == {'FINISHED'})

    select_only(stamp_wall)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(stamp_wall.data)
    for face in bm.faces:
        face.select = True
    bmesh.update_edit_mesh(stamp_wall.data)

    # Side-by-side (same v, u offset by exactly the source's own uv-width) -
    # deliberately mirrors test_ticket03_stamp_overlay.py's flush-adjacent
    # arrangement: predominantly horizontal displacement -> "beside" ->
    # vertical match, top/bottom tie broken to top.
    first_uv = (0.30, 0.50)
    second_uv = (0.30 + 1.0 / 8.0, 0.50)

    stamp_result_1 = bpy.ops.cgml.semantic_stamp(position_uv=first_uv)
    check("Semantic Stamp click #1 finishes", stamp_result_1 == {'FINISHED'}, str(stamp_result_1))
    stamp_result_2 = bpy.ops.cgml.semantic_stamp(position_uv=second_uv)
    check("Semantic Stamp click #2 finishes", stamp_result_2 == {'FINISHED'}, str(stamp_result_2))
    bpy.ops.object.mode_set(mode='OBJECT')

    stamped = [
        o for o in bpy.data.objects
        if o is not stamp_source and o.parent is stamp_wall and o.get("cgml_source") == "semantic_stamp"
    ]
    check("both Semantic Stamp clicks produced independent copies", len(stamped) == 2, f"got {len(stamped)}")

    if len(stamped) == 2:
        stamp_a, stamp_b = stamped
        # Sort by world X so "source"/"target" is deterministic regardless of
        # dict/creation order.
        stamp_source_opening, stamp_target_opening = sorted(
            (stamp_a, stamp_b), key=lambda o: o.matrix_world.translation.x,
        )

        select_only(stamp_source_opening, stamp_target_opening)
        check("Align Objects poll() accepts the two Stamp-placed openings",
              bpy.ops.cgml.align_objects.poll())

        op_result = bpy.ops.cgml.align_objects('EXEC_DEFAULT')
        check("Align Objects finishes against the Stamp-placed pair", op_result == {'FINISHED'}, str(op_result))

        check(
            "Stamp pair: source's top edge now matches target's top edge (opening geometry moved)",
            abs(top_z(stamp_source_opening) - top_z(stamp_target_opening)) < 1e-4,
            f"source top={top_z(stamp_source_opening)} target top={top_z(stamp_target_opening)}",
        )
        stamp_pair = next(
            (p for p in pairs_for_wall_children(stamp_wall) if p.opening is stamp_source_opening), None,
        )
        check(
            "Stamp pair: source's wall ring was found and stayed paired (re-cut in sync)",
            stamp_pair is not None and stamp_pair.in_sync,
            f"pair={stamp_pair}",
        )

    # ======================================================================
    # 3. Align Objects against an "imported" pair - geometrically identical
    #    to an authored beside pair, but with cgml_opening_link stripped from
    #    both fill objects and the wall's ring materials, so pairing can only
    #    succeed through the legacy vertex-identity fallback (the same path
    #    a real CityGML import - which never mints that link - relies on).
    # ======================================================================
    legacy_wall = make_wall("legacy_wall", [(0, 0, 0), (10, 0, 0), (10, 0, 4), (0, 0, 4)])
    ctx = None
    from citygml_importer_exporter.shared.facade_surface_resolver import resolve_surface_context
    ctx = resolve_surface_context(legacy_wall, 0)

    legacy_source = place_semantic_element(
        FacadeElementDefinition(semantic_type="Window", width=1.0, height=1.0),
        ctx, PlacementRequest(position_uv=(0.30, 0.50)),
    )
    legacy_target = place_semantic_element(
        FacadeElementDefinition(semantic_type="Window", width=1.0, height=0.6),
        ctx, PlacementRequest(position_uv=(0.60, 0.575)),
    )

    # Strip the authored link from both sides - simulating a genuine CityGML
    # import, which never mints cgml_opening_link at all (ADR 0004 D2 only
    # applies to authoring).
    for fill in (legacy_source, legacy_target):
        if OPENING_LINK_KEY in fill.keys():
            del fill[OPENING_LINK_KEY]
    for mat in legacy_wall.data.materials:
        if mat.get(OPENING_LINK_KEY):
            del mat[OPENING_LINK_KEY]

    check(
        "legacy fixture: neither fill carries an opening link (genuinely link-less, not vacuous)",
        not legacy_source.get(OPENING_LINK_KEY) and not legacy_target.get(OPENING_LINK_KEY),
    )
    pre_align_pair = next(
        (p for p in pairs_for_wall_children(legacy_wall) if p.opening is legacy_source), None,
    )
    check(
        "legacy fixture: the vertex-identity fallback alone still pairs the source with its ring",
        pre_align_pair is not None and pre_align_pair.in_sync,
        f"pair={pre_align_pair}",
    )

    legacy_source_top_before = top_z(legacy_source)
    try:
        legacy_result = align_source_to_target(legacy_source, legacy_target)
    except ValueError as e:
        message = str(e)
        check(
            "legacy (link-less) pair: Align Objects fails with a clear, specific message "
            "(not a silent no-op)",
            bool(message.strip()) and (
                legacy_source.name in message or legacy_target.name in message
                or "diagonal" in message or "WallSurface" in message
            ),
            message,
        )
    else:
        check("legacy (link-less) pair: Align Objects returns a real result, not None", legacy_result is not None)
        check(
            "legacy (link-less) pair: the source opening's geometry actually moved (not a silent no-op)",
            abs(top_z(legacy_source) - legacy_source_top_before) > 1e-6,
            f"top before={legacy_source_top_before} after={top_z(legacy_source)}",
        )
        check(
            "legacy (link-less) pair: source's top edge now matches target's top edge",
            abs(top_z(legacy_source) - top_z(legacy_target)) < 1e-4,
            f"source top={top_z(legacy_source)} target top={top_z(legacy_target)}",
        )
        check("legacy (link-less) pair: align_source_to_target reports the ring as synced", legacy_result.synced)
        post_align_pair = next(
            (p for p in pairs_for_wall_children(legacy_wall) if p.opening is legacy_source), None,
        )
        check(
            "legacy (link-less) pair: still paired (via the same vertex-identity fallback) and in sync after align",
            post_align_pair is not None and post_align_pair.in_sync,
            f"pair={post_align_pair}",
        )
        check(
            "legacy (link-less) pair: still no opening link was minted by the align (stays a genuine legacy pair)",
            not legacy_source.get(OPENING_LINK_KEY) and not legacy_target.get(OPENING_LINK_KEY),
        )

    if FAILURES:
        print(f"\n[FAIL] ticket 05 (MVP integration and regression) NOT satisfied ({len(FAILURES)} failure(s)):")
        for m in FAILURES:
            print(f"  {m}")
        sys.exit(1)
    print("\n[ALL PASS] ticket 05 (MVP integration and regression) satisfied")


main()
