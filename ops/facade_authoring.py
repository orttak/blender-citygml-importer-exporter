# Blender Plugin: 3DCityDB / CityGML - Importer / Exporter
# Author: Virtual City Systems
# Year: 2026
"""Thin-adapter operators for LoD3 facade authoring (ADR 0004 / facade-authoring
ticket 02). Only the Edit-Mode face context-menu skeleton and the inline
"split into surfaces" action (D6) land here; Draw/Stamp are later tickets.
Every geometry/semantics decision lives in ``shared/facade_surface_resolver.py``
and ``shared/facade_placement.py`` - this module only reads the selected face
and calls those.
"""

from __future__ import annotations

import bmesh
from bpy.types import Menu, Operator

from ..shared.facade_surface_resolver import surface_needs_split, split_into_semantic_surfaces
from ..shared.semantic_tree import is_boundary_surface


def _selected_face(context):
    """The active mesh object + its single selected face index in Edit Mode,
    or ``(None, -1)`` if that precondition isn't met."""
    obj = context.active_object
    if obj is None or obj.type != 'MESH' or obj.mode != 'EDIT':
        return None, -1
    bm = bmesh.from_edit_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    selected = [f for f in bm.faces if f.select]
    if len(selected) != 1:
        return None, -1
    return obj, selected[0].index


class CGML_OT_split_surfaces(Operator):
    """Split a merged (un-exploded) Building/BuildingPart mesh into per-surface
    WallSurface/RoofSurface/... objects (ADR 0004 D6), so the selected face
    becomes resolvable to a facade SurfaceContext."""

    bl_idname = "cgml.split_surfaces"
    bl_label = "Split into Surfaces"
    bl_description = (
        "Split this merged building mesh into per-surface WallSurface/"
        "RoofSurface/... objects so facade elements can be drawn on it"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == 'MESH' and obj.mode == 'EDIT'

    def execute(self, context):
        obj, face_index = _selected_face(context)
        if obj is None:
            self.report({'WARNING'}, "Select exactly one face to split its building")
            return {'CANCELLED'}
        if is_boundary_surface(obj):
            self.report({'INFO'}, f"'{obj.name}' is already an exploded surface object")
            return {'CANCELLED'}
        if not surface_needs_split(obj, face_index):
            self.report({'WARNING'}, "Selected face has no recognizable CityGML surface type to split")
            return {'CANCELLED'}

        exploded = split_into_semantic_surfaces(obj)
        if not exploded:
            self.report({'WARNING'}, f"'{obj.name}' had nothing recognizable to split")
            return {'CANCELLED'}

        self.report({'INFO'}, f"Split '{obj.name}' into per-surface objects")
        return {'FINISHED'}


class CGML_MT_facade_context(Menu):
    """CityGML Facade quick-actions submenu (Edit-Mode face context menu,
    ADR 0004 D9). Draw Window/Door/Balcony/Start Stamp are added by later
    tickets; this menu skeleton ships with the Split action only."""

    bl_label = "CityGML Facade"
    bl_idname = "CGML_MT_facade_context"

    def draw(self, context):
        layout = self.layout
        layout.operator(CGML_OT_split_surfaces.bl_idname, icon='MOD_EXPLODE')


def draw_facade_context_menu(self, context):
    """Append 'CityGML Facade' to the Edit-Mode mesh face context menu."""
    obj = context.active_object
    if obj is None or obj.type != 'MESH' or obj.mode != 'EDIT':
        return
    layout = self.layout
    layout.separator()
    layout.menu(CGML_MT_facade_context.bl_idname, icon='HOME')


classes = (
    CGML_OT_split_surfaces,
    CGML_MT_facade_context,
)
