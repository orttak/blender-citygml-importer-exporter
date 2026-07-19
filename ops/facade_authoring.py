# Blender Plugin: 3DCityDB / CityGML - Importer / Exporter
# Author: Virtual City Systems
# Year: 2026
"""Thin-adapter operators for LoD3 facade authoring (ADR 0004 / facade-authoring
tickets 02-03). The Edit-Mode face context-menu, the inline "split into
surfaces" action (D6), and "Draw Window" (D9) land here; Door/Balcony/Stamp
are later tickets. Every geometry/semantics decision lives in
``shared/facade_surface_resolver.py`` and ``shared/facade_placement.py`` -
this module only reads the selected face + mouse and calls those. The one
other thing it reads from is ``Openings_Cutter/Openings_Cutter.py``'s
face-selection-free snap and mouse-to-plane machinery (per the ticket:
"Reuse Openings_Cutter's face-selection + snap + placement machinery") -
that's UI plumbing (turning a mouse position into a snapped world point),
not a geometry/semantics decision, so it stays outside the "calls those two
shared modules" rule above.
"""

from __future__ import annotations

import bmesh
import bpy
import gpu
from bpy.props import FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from bpy.types import Menu, Operator
from gpu_extras.batch import batch_for_shader

from ..Openings_Cutter.Openings_Cutter import (
    build_opening_cutter_snap_cache,
    draw_opening_cutter_snap_marker,
    project_opening_cutter_mouse_to_plane,
    resolve_opening_cutter_snap_mouse,
)
from ..shared.facade_placement import (
    FacadeElementDefinition,
    PlacementRequest,
    place_semantic_element,
    surface_rect_from_drag,
    surface_uv_from_world_point,
)
from ..shared.facade_surface_resolver import (
    resolve_surface_context,
    resolve_surface_context_for_face,
    split_into_semantic_surfaces,
    surface_needs_split,
)
from ..shared.semantic_tree import is_boundary_surface

# "Default-sized" element dropped by a single click with no drag (design doc
# §8.3's own example proposal dimensions - a typical residential window).
DEFAULT_WINDOW_WIDTH = 1.2
DEFAULT_WINDOW_HEIGHT = 1.4
# Keep the UI adapter aligned with FacadeElementDefinition's authoring
# default. Passing 0.0 here overrides that dataclass default and silently
# turns a new Window back into a planar face.
DEFAULT_WINDOW_DEPTH = 0.04
# Screen-pixel movement below which a press+release is a "click" (default
# size), not a "drag" (exact rectangle) - matches Openings_Cutter's own
# drag-vs-click convention.
DRAG_CLICK_THRESHOLD_PX = 4.0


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


class CGML_OT_facade_draw(Operator):
    """Draw a facade element on the selected Edit-Mode face (ADR 0004 D9).

    A thin adapter, nothing more: it resolves the selected face to a
    ``SurfaceContext`` (reusing ticket 02's resolver, including its
    transparent one-click merged-building split), reads a click/drag from
    Openings_Cutter's existing snap + mouse-to-plane machinery to build a
    ``FacadeElementDefinition``/``PlacementRequest``, and calls
    ``place_semantic_element`` - the sole geometry/semantics sink. No
    geometry or semantics logic lives here.

    ``execute()`` alone is fully self-sufficient (object_name/face_index are
    registered properties, not plain Python attributes) so it works
    identically for: the interactive click/drag finishing the modal below,
    Blender's native F9 "Adjust Last Operation" redo panel re-running it with
    tweaked width/height, and a direct headless call.
    """

    bl_idname = "cgml.facade_draw"
    bl_label = "Draw Facade Element"
    bl_description = "Draw a CityGML LoD3 facade element on the selected face"
    bl_options = {'REGISTER', 'UNDO'}

    # The element kind - fixed by the menu item that invoked this operator
    # ("the type comes from the menu item", not a mid-flow dialog). Only
    # "Window" is implemented (ticket 01/03); Door/Balcony reuse this same
    # operator in later tickets.
    semantic_type: StringProperty(default="Window", options={'HIDDEN'})

    # Resolved target, persisted as registered properties (not plain instance
    # attributes) so they survive Blender re-running execute() for the F9
    # redo panel - re-running invoke() is not part of that flow.
    object_name: StringProperty(default="", options={'HIDDEN'})
    face_index: IntProperty(default=-1, options={'HIDDEN'})

    # Redo-adjustable placement (F9 panel): the final, already-resolved
    # numbers - the operator itself does all click/drag arithmetic once, up
    # front, so execute() never re-touches the mouse.
    position_uv: FloatVectorProperty(name="Position (U, V)", size=2, default=(0.5, 0.5))
    width: FloatProperty(name="Width", default=DEFAULT_WINDOW_WIDTH, min=0.1)
    height: FloatProperty(name="Height", default=DEFAULT_WINDOW_HEIGHT, min=0.1)
    depth: FloatProperty(name="Depth", default=DEFAULT_WINDOW_DEPTH, min=0.0)
    frame_thickness: FloatProperty(name="Frame Thickness", default=0.0, min=0.0)
    wall_offset: FloatProperty(name="Wall Offset", default=0.0)

    _handle = None
    _surface = None
    start_mouse = None
    current_mouse = None
    _start_world = None
    snap_cache = None
    current_snap_active = False

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == 'MESH' and obj.mode == 'EDIT'

    def _resolve_selected_surface(self, context):
        """Resolve the current Edit-Mode selection to a validated WallSurface
        ``SurfaceContext``, or ``None`` (having already ``self.report``'d
        why) if it can't be. Shared by ``invoke()`` and ``execute()``'s
        no-``object_name`` fallback so both entry points validate the same
        way, once."""
        obj, face_index = _selected_face(context)
        if obj is None:
            self.report({'WARNING'}, "Select exactly one face to draw a facade element")
            return None
        try:
            surface = resolve_surface_context_for_face(obj, face_index)
        except ValueError as e:
            self.report({'WARNING'}, str(e))
            return None
        if surface.semantic_type.lower() != "wallsurface":
            self.report(
                {'WARNING'},
                f"Draw {self.semantic_type} needs a WallSurface face, "
                f"got {surface.semantic_type or 'an unrecognized surface'}",
            )
            return None
        return surface

    # -- interactive entry: resolve the face, then wait for a click/drag ----
    def invoke(self, context, event):
        if context.area is None or context.area.type != 'VIEW_3D':
            self.report({'ERROR'}, "Only available in the 3D viewport.")
            return {'CANCELLED'}

        surface = self._resolve_selected_surface(context)
        if surface is None:
            return {'CANCELLED'}

        self.object_name = surface.object_name
        self.face_index = surface.face_indices[0]
        self._surface = surface
        self.start_mouse = None
        self._start_world = None
        self.snap_cache = build_opening_cutter_snap_cache(context)
        self.current_mouse, self.snap_cache, self.current_snap_active = resolve_opening_cutter_snap_mouse(
            context, (event.mouse_region_x, event.mouse_region_y), snap_cache=self.snap_cache,
        )

        args = (self, context)
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_callback, args, 'WINDOW', 'POST_PIXEL')
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if context.area:
            context.area.tag_redraw()

        if event.type == 'MOUSEMOVE':
            self.current_mouse, self.snap_cache, self.current_snap_active = resolve_opening_cutter_snap_mouse(
                context, (event.mouse_region_x, event.mouse_region_y), snap_cache=self.snap_cache,
            )
            return {'RUNNING_MODAL'}

        if event.type in {'ESC', 'RIGHTMOUSE'}:
            self._finish(context)
            return {'CANCELLED'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            mouse_xy = (event.mouse_region_x, event.mouse_region_y)
            world_pt, resolved_mouse, self.snap_cache, self.current_snap_active = project_opening_cutter_mouse_to_plane(
                context, mouse_xy, self._surface.origin_world, self._surface.normal_world, snap_cache=self.snap_cache,
            )
            if world_pt is None:
                self.report({'WARNING'}, "Could not project the click onto the surface plane.")
                self._finish(context)
                return {'CANCELLED'}
            self.start_mouse = resolved_mouse
            self._start_world = world_pt
            self.current_mouse = resolved_mouse
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if self.start_mouse is None:
                return {'RUNNING_MODAL'}

            mouse_xy = (event.mouse_region_x, event.mouse_region_y)
            world_pt, resolved_mouse, self.snap_cache, self.current_snap_active = project_opening_cutter_mouse_to_plane(
                context, mouse_xy, self._surface.origin_world, self._surface.normal_world, snap_cache=self.snap_cache,
            )
            self._finish(context)
            if world_pt is None:
                self.report({'WARNING'}, "Could not project the click onto the surface plane.")
                return {'CANCELLED'}

            dx = resolved_mouse[0] - self.start_mouse[0]
            dy = resolved_mouse[1] - self.start_mouse[1]
            if (dx * dx + dy * dy) < (DRAG_CLICK_THRESHOLD_PX * DRAG_CLICK_THRESHOLD_PX):
                # Single click: default-sized element centred on the click.
                self.position_uv = surface_uv_from_world_point(self._surface, self._start_world)
            else:
                # Click-drag: exact rectangle between the two corners.
                position_uv, width, height = surface_rect_from_drag(self._surface, self._start_world, world_pt)
                self.position_uv = position_uv
                self.width = width
                self.height = height

            # A direct Python method call, not a fresh bpy.ops.cgml.facade_draw()
            # dispatch - the whole gesture (invoke's face resolve through this
            # placement) stays inside the ONE top-level operator invocation
            # Blender pushes a single undo step for. This is precisely what the
            # old flow got wrong: SURFACEBOX_OT_DrawBox finished as its own
            # top-level operator, then separately re-dispatched
            # bpy.ops.surfacebox.type_dialog("INVOKE_DEFAULT") - a second,
            # independent top-level call, hence a second undo step.
            return self.execute(context)

        return {'RUNNING_MODAL'}

    def _finish(self, context):
        self.snap_cache = None
        self.current_snap_active = False
        if self._handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            self._handle = None

    @staticmethod
    def draw_callback(self, context):
        if self.start_mouse is not None and self.current_mouse is not None:
            x1, y1 = self.start_mouse
            x2, y2 = self.current_mouse
            verts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
            indices = ((0, 1), (1, 2), (2, 3), (3, 0))

            shader = gpu.shader.from_builtin("UNIFORM_COLOR")
            batch = batch_for_shader(shader, "LINES", {"pos": verts}, indices=indices)
            gpu.state.blend_set("ALPHA")
            gpu.state.line_width_set(2.0)
            shader.bind()
            shader.uniform_float("color", (0.1, 0.7, 1.0, 1.0))
            batch.draw(shader)
            gpu.state.line_width_set(1.0)
            gpu.state.blend_set("NONE")

        if self.current_snap_active:
            draw_opening_cutter_snap_marker(self.current_mouse)

    # -- headless-sufficient placement: redo panel + direct/testing calls ---
    def execute(self, context):
        if self.object_name:
            wall = bpy.data.objects.get(self.object_name)
            if wall is None:
                self.report({'ERROR'}, f"'{self.object_name}' no longer exists")
                return {'CANCELLED'}
            try:
                surface = resolve_surface_context(wall, self.face_index)
            except ValueError as e:
                self.report({'ERROR'}, str(e))
                return {'CANCELLED'}
        else:
            surface = self._resolve_selected_surface(context)
            if surface is None:
                return {'CANCELLED'}
            self.object_name = surface.object_name
            self.face_index = surface.face_indices[0]

        definition = FacadeElementDefinition(
            semantic_type=self.semantic_type,
            width=self.width,
            height=self.height,
            depth=self.depth,
            frame_thickness=self.frame_thickness,
            wall_offset=self.wall_offset,
            generator_name="facade_draw",
        )
        placement = PlacementRequest(position_uv=tuple(self.position_uv), source="manual_draw")

        try:
            fill = place_semantic_element(definition, surface, placement)
        except (ValueError, RuntimeError, NotImplementedError) as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        self.report({'INFO'}, f"Placed {self.semantic_type} '{fill.name}' on '{surface.object_name}'")
        return {'FINISHED'}


class CGML_MT_facade_context(Menu):
    """CityGML Facade quick-actions submenu (Edit-Mode face context menu,
    ADR 0004 D9). Draw Door/Balcony/Start Stamp are added by later tickets."""

    bl_label = "CityGML Facade"
    bl_idname = "CGML_MT_facade_context"

    def draw(self, context):
        layout = self.layout
        layout.operator(
            CGML_OT_facade_draw.bl_idname, text="Draw Window", icon='MOD_BUILD',
        ).semantic_type = 'Window'
        layout.separator()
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
    CGML_OT_facade_draw,
    CGML_MT_facade_context,
)
