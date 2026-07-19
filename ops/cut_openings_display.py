# Blender Plugin: 3DCityDB / CityGML - Importer / Exporter
# Author: Virtual City Systems
# Year: 2026
"""
Interim "Cut Openings for Display" operator (ADR 0003).

The importer emits every ``gml:interior`` opening ring as its own solid filled
face and never cuts the hole into the wall's exterior face (see
``io_v2/reader/geometry.py`` face-build loop, and ADR 0003). As a result LoD3
Window/Door detail is either z-fighting (opening coplanar with the wall) or
occluded (opening recessed behind the solid wall). This operator is the
**interim, opt-in, display-only** fix: it re-tessellates each wall polygon that
has interior rings so the hole is genuinely open
(``mathutils.geometry.tessellate_polygon``), making openings visible at any
recess depth, uniformly across coplanar and recessed source data.

**This changes mesh topology and therefore breaks CityGML export** for the
touched objects (the exporter reconstructs rings from the one-face-per-ring
topology, and the ticket-09 guard pairs wall interior-ring faces to Windows by
vertex identity). That is accepted for an inspection tool: every touched
object is marked with ``obj["cgml_display_cut"] = True`` so the exporter can warn, export halts
loudly on the ticket-09 guard rather than corrupting silently, and the source
CityGML is untouched (re-import to export). The permanent fix (ADR 0003 target:
separate export/source ring data from a holed display mesh) supersedes this
operator, at which point this file is deleted.

Fallback contract (ADR 0003, decision 3): if ``tessellate_polygon`` raises OR
returns geometry whose total area does not match the expected holed-polygon
area (it can silently return bad triangles on non-planar input), the polygon is
left exactly as-is and a deduplicated warning is recorded. Import/inspection
never aborts on a single bad polygon.
"""

from __future__ import annotations

import bpy
import mathutils.geometry as mg
from bpy.types import Operator, Panel
from mathutils import Vector

from ..shared.ring_opening_sync import building_ancestor

DISPLAY_CUT_FLAG = "cgml_display_cut"

# Area agreement tolerance between the tessellated triangles and the expected
# holed-polygon area (exterior area minus interior areas). Relative, with a
# small absolute floor so sub-mm polygons don't divide by ~0.
_AREA_REL_TOL = 0.02
_AREA_ABS_TOL = 1e-4

def _newell(coords) -> Vector:
    """Newell vector of a 3D polygon loop. Its length is twice the loop's area;
    its direction is the loop's (right-hand) normal."""
    n = Vector((0.0, 0.0, 0.0))
    m = len(coords)
    for i in range(m):
        a = coords[i]
        b = coords[(i + 1) % m]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


def _loop_area(coords) -> float:
    """Unsigned area of a 3D planar polygon loop."""
    if len(coords) < 3:
        return 0.0
    return _newell(coords).length * 0.5


def _tri_area(a, b, c) -> float:
    return (b - a).cross(c - a).length * 0.5


def _loop_normal(coords) -> Vector:
    """Outward normal of a 3D planar polygon loop."""
    return _newell(coords).normalized().normalized()


def _material_poly_key(mat):
    """Grouping key: the source ``gml:Polygon`` id a face belongs to.

    Both exterior and interior-ring faces carry ``ExteriorPolyId`` (set in
    ``io_v2/reader/materials.py``); ``gml_polygon_id`` is the exterior face's
    fallback. Returns ``None`` for faces with no polygon identity (nothing to
    group / cut)."""
    if mat is None:
        return None
    key = mat.get("ExteriorPolyId") or mat.get("gml_polygon_id")
    return str(key) if key else None


def _is_interior_material(mat) -> bool:
    return bool(mat is not None and mat.get("Interior"))


def cut_openings_scene(objects, warn):
    """Open every wall polygon's ``gml:interior`` holes across the given objects.

    Grouping is **scene-wide, in world space**, not per-object: with
    ``use_semantic_objects`` on, the explode step puts a wall polygon's exterior
    face and its interior-ring faces in *different* objects, so a per-object
    grouping finds only isolated halves. Faces are grouped by their source
    ``gml:Polygon`` id (``ExteriorPolyId``/``gml_polygon_id``) regardless of
    which object they landed in; the open-hole triangles are built in the
    object that owns the exterior face.

    Window and Door geometry is never moved or offset.  Returns
    ``(cut, skipped, failed, touched_objects)``. ``warn``
    receives one deduplicated message string per problem polygon."""
    import bmesh
    from collections import defaultdict

    # --- Phase 1: read-only scan, group by source polygon in world space ---
    groups: dict[str, dict] = {}
    for obj in objects:
        me = obj.data
        if me is None or not me.polygons or not me.materials:
            continue
        mw = obj.matrix_world
        for p in me.polygons:
            mat = me.materials[p.material_index] if p.material_index < len(me.materials) else None
            key = _material_poly_key(mat)
            if key is None:
                continue
            world_loop = [(mw @ me.vertices[i].co).copy() for i in p.vertices]
            g = groups.setdefault(key, {"ext": [], "int": []})
            if _is_interior_material(mat):
                g["int"].append((obj, p.index, world_loop))
            else:
                g["ext"].append((obj, p.index, world_loop, p.material_index))

    # --- Phase 2: decide per polygon, plan edits per object ---
    plan_delete: dict = defaultdict(set)   # obj -> {poly_index, ...}
    plan_add: dict = defaultdict(list)     # obj -> [(a_world, b_world, c_world, mat_index), ...]
    cut = skipped = failed = 0

    for key, g in groups.items():
        if not g["int"]:
            continue  # plain wall/roof polygon, no opening to cut
        if len(g["ext"]) != 1:
            skipped += 1
            warn(f"polygon {key}: expected exactly one exterior face, found {len(g['ext'])}")
            continue

        ext_obj, ext_pidx, ext_world, ext_mat = g["ext"][0]
        int_world_loops = [w for (_o, _i, w) in g["int"]]

        polylines = [ext_world] + int_world_loops

        # --- tessellation + fallback contract (ADR 0003 decision 3) ---
        try:
            tris = mg.tessellate_polygon(polylines)
        except (ValueError, RuntimeError):
            failed += 1
            warn(f"polygon {key}: tessellate_polygon failed, left uncut")
            continue

        pts = list(ext_world)
        for loop in int_world_loops:
            pts.extend(loop)
        n_pts = len(pts)

        expected_area = _loop_area(ext_world) - sum(_loop_area(ic) for ic in int_world_loops)
        got_area = 0.0
        valid_tris = []
        ok = bool(tris)
        for tri in tris:
            if len(tri) != 3 or any((i < 0 or i >= n_pts) for i in tri):
                ok = False
                break
            got_area += _tri_area(pts[tri[0]], pts[tri[1]], pts[tri[2]])
            valid_tris.append(tri)
        if ok:
            tol = max(_AREA_ABS_TOL, _AREA_REL_TOL * expected_area)
            ok = abs(got_area - expected_area) <= tol
        if not ok:
            failed += 1
            warn(f"polygon {key}: tessellation area mismatch (got {got_area:.4f}, expected {expected_area:.4f}), left uncut")
            continue

        # Plan: delete the solid exterior face and every interior fill face;
        # add the open-hole triangles into the exterior face's object, oriented
        # to the original exterior face's outward normal (tessellate_polygon's
        # winding follows the input ring orientation, which is not guaranteed
        # consistent across sources - a flipped wall renders dark/inside-out).
        ext_normal = _loop_normal(ext_world)
        plan_delete[ext_obj].add(ext_pidx)
        for (io, ii, _w) in g["int"]:
            plan_delete[io].add(ii)
        for tri in valid_tris:
            plan_add[ext_obj].append((pts[tri[0]], pts[tri[1]], pts[tri[2]], ext_mat, ext_normal))
        cut += 1

    # --- Phase 3: apply edits, one bmesh per touched object ---
    touched = set(plan_delete) | set(plan_add)
    for obj in touched:
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        del_faces = [bm.faces[i] for i in plan_delete.get(obj, ()) if i < len(bm.faces)]
        mwi = obj.matrix_world.inverted()
        nmat = mwi.to_3x3()
        for (a, b, c, mi, world_normal) in plan_add.get(obj, ()):
            try:
                nf = bm.faces.new((bm.verts.new(mwi @ a), bm.verts.new(mwi @ b), bm.verts.new(mwi @ c)))
            except ValueError:
                continue  # degenerate/duplicate triangle
            if mi < len(me.materials):
                nf.material_index = mi
            nf.normal_update()
            if nf.normal.dot((nmat @ world_normal).normalized()) < 0.0:
                nf.normal_flip()
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bm.normal_update()
        bm.to_mesh(me)
        me.update()
        bm.free()
        obj[DISPLAY_CUT_FLAG] = True

    return (cut, skipped, failed, touched)


def _cut_targets(context):
    """Return a complete semantic scope for the display cut.

    A cut needs both the Window's interior-ring face and its wall's exterior
    face.  Those can be separate mesh objects after semantic explode, so using
    a selected Window object literally produces an empty grouping and a silent
    zero-cut result.  Selection therefore scopes the operation to its owning
    Building/BuildingPart; without a semantic ancestor, preserve the previous
    literal-selection behaviour.
    """
    selected = [o for o in context.selected_objects if o.type == 'MESH']
    if not selected:
        return [o for o in context.scene.objects if o.type == 'MESH']

    buildings = {building_ancestor(o) for o in selected}
    buildings.discard(None)
    if not buildings:
        return selected

    return [
        o for o in context.scene.objects
        if o.type == 'MESH' and building_ancestor(o) in buildings
    ]


class CGML3_OT_CutOpeningsDisplay(Operator):
    """Cut window/door openings into wall surfaces for display.

    Interim, display-only (ADR 0003). Opens each wall polygon's gml:interior
    holes so recessed/coplanar Windows and Doors become visible. Changes wall
    topology only; Window and Door geometry is left unchanged."""

    bl_idname = "cgml3.cut_openings_display"
    bl_label = "Cut Openings for Display"
    bl_description = (
        "Open gml:interior holes in wall surfaces so recessed/coplanar Windows "
        "and Doors become visible. Display-only: changes topology and breaks "
        "export for these objects - re-import to export. Undo to restore"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        selected = [o for o in context.selected_objects if o.type == 'MESH']
        targets = _cut_targets(context)
        # Skip objects already cut (idempotency); scene-wide grouping means a
        # single already-cut object no longer contributes interior faces.
        targets = [o for o in targets if o.data and o.data.polygons and not o.get(DISPLAY_CUT_FLAG)]
        already = len([o for o in (selected or context.scene.objects) if o.type == 'MESH' and o.get(DISPLAY_CUT_FLAG)])
        if not targets:
            self.report({'WARNING'}, "No un-cut mesh objects to process" + (" (all already cut)" if already else ""))
            return {'CANCELLED'}

        wm = context.window_manager
        warned: dict[str, int] = {}

        def warn(msg):
            warned[msg] = warned.get(msg, 0) + 1

        wm.progress_begin(0, len(targets))
        try:
            wm.progress_update(0)
            cut, skipped, failed, touched = cut_openings_scene(targets, warn)
            wm.progress_update(len(targets))
        finally:
            wm.progress_end()

        for msg, count in list(warned.items())[:20]:
            self.report({'WARNING'}, f"Cut Openings: {msg}" + (f" (x{count})" if count > 1 else ""))
        if len(warned) > 20:
            self.report({'WARNING'}, f"Cut Openings: +{len(warned) - 20} more distinct warnings")

        self.report(
            {'INFO'},
            f"Cut Openings: {cut} openings cut across {len(touched)} object(s); "
            f"{already} already cut; {failed} left uncut (fallback). "
            f"Display-only - re-import to export.",
        )
        return {'FINISHED'}


class CGML3_PT_CutOpeningsDisplay(Panel):
    bl_label = "Cut Openings (Display)"
    bl_idname = "CGML3_PT_cut_openings_display"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CityGML"
    bl_options = {"DEFAULT_CLOSED"}
    bl_order = 32

    def draw(self, context):
        layout = self.layout
        box = layout.box()
        box.label(text="Display-only (ADR 0003)", icon="INFO")
        box.label(text="Opens wall holes; preserves Window/Door geometry.")
        box.label(text="Breaks export for cut objects -")
        box.label(text="re-import the source to export.")
        col = layout.column(align=True)
        col.label(text="Selected objects (or whole scene):")
        col.operator(CGML3_OT_CutOpeningsDisplay.bl_idname, icon="MOD_BOOLEAN")


classes = (
    CGML3_OT_CutOpeningsDisplay,
    CGML3_PT_CutOpeningsDisplay,
)
