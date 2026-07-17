# Blender Plugin: 3DCityDB / CityGML - Importer / Exporter
# Author: Virtual City Systems
# Year: 2026
"""
Wall-ring <-> Window-opening desync detection and bidirectional sync
(ticket 09 of docs/agent/semantic-hierarchy).

Once ticket 06 explodes a flat Building mesh into WallSurface/Window
objects, a wall's ``gml:interior`` ring and its Window's matching outward
face are two copies of the same outline living in two different meshes
(README.md decision 5/section 1.3). Move one in the viewport and the other
stays put - the model still passes schema validation while being
geometrically wrong. This module finds that mismatch before export and
offers a user-driven, bidirectional fix. Nothing in this module runs
automatically; every function here is only ever invoked by an explicit
export-time check or an explicit user-triggered operator (``ops/
ring_opening_sync.py``).

**Open question 1 (README.md section 6): how is a ring paired with its
opening?** Answered by direct inspection (docs/agent/semantic-hierarchy
ticket 09 investigation) - there is no stored ring-to-opening id anywhere
in the pipeline. ``filling_parent_surface_id``/``opening_surface_id``
(``io/reader/materials.py``) is a *wall-level* link only: which WallSurface
a Window's faces belong to, never which of that wall's several rings is
"its" ring. The importer creates a wall's ``gml:interior`` ring face and
its Window's matching outward-facing frame face from the *same* source
``gml:Polygon`` vertex list, so at import time the two are byte-identical
in world space (verified against the Railway LoD3 fixture: all 15 wall
rings have an exact vertex match to exactly one Window sub-polygon).
**That vertex identity is therefore the pairing key this module uses**:
for a given wall, its interior-ring faces are matched to its child Window
objects by nearest vertex-loop distance (``_best_alignment`` below), not
by any id, narrowed first to only the Window objects actually parented to
that wall (via ``filling_parent_surface_id``) so unrelated walls never
cross-match.

Doors are excluded **by construction**, not by omission: a Door is cut
directly into its own wall's exterior boundary rather than creating a
``gml:interior`` hole (verified: the wall containing a Door has a
notched, non-rectangular exterior boundary and owns no Door-specific
interior ring). Doors are therefore never candidates for pairing in
``find_ring_opening_pairs`` and can never be flagged as desynced.

**Open question 2: what are the rings *inside* a Window's own polygon?**
Verified by inspection: each Window's outward-facing frame face has its
own, smaller, concentric interior ring (a frame reveal / glazing
boundary), entirely internal to that Window's own geometry. It has no
relationship to the wall it fills and is correctly ignored here - see
``_opening_candidate_faces``.
"""

from __future__ import annotations

import math
from typing import NamedTuple

import bpy
from mathutils import Vector

from .semantic_tree import _is_boundary_surface, _is_opening

# 1 cm. Chosen to absorb float round-trip noise (local<->world matrix
# multiplication, mesh copy/merge during import/export) without absorbing
# any edit a user could plausibly make in the viewport - a deliberate,
# named tolerance, not an accidental float ``==``. Exposed as a module
# constant so the export check and both sync operators agree on exactly
# one definition of "in sync".
RING_OPENING_SYNC_TOLERANCE_M = 0.01

_WINDOW_FEATURE_TYPES = {"window", "windowsurface"}


def _is_window_opening(obj) -> bool:
    """True only for Window/WindowSurface openings - never Door/DoorSurface.
    Doors have no wall interior ring to pair with (see module docstring)."""
    if not _is_opening(obj):
        return False
    feat = str(obj.get("cgml3_feature") or "").strip().lower()
    return feat in _WINDOW_FEATURE_TYPES


def _collect_semantic_children(building_obj):
    """Every descendant boundary-surface/opening MESH object of
    ``building_obj``, not descending into nested Building/BuildingPart
    parts. Deliberately duplicated from (rather than imported out of) the
    equivalent closure in ``io/writer/exporter.py`` - that copy is a
    nested function local to the export closure and not importable; this
    codebase's established convention (ticket 08) is duplication here over
    a forced shared refactor of an unrelated module's internals."""
    collected = []
    stack = list(getattr(building_obj, "children", []) or [])
    while stack:
        child = stack.pop(0)
        feat = str(child.get("cgml3_feature") or "").strip()
        if feat in ("Building", "BuildingPart"):
            continue
        if getattr(child, "type", None) == "MESH" and (
            _is_boundary_surface(child) or _is_opening(child)
        ):
            collected.append(child)
        stack.extend(list(getattr(child, "children", []) or []))
    return collected


def _building_ancestor(obj):
    """Walk up ``obj.parent`` until a Building/BuildingPart is found (``obj``
    itself qualifies). Returns ``None`` if ``obj`` has no such ancestor."""
    cur = obj
    while cur is not None:
        feat = str(cur.get("cgml3_feature") or "").strip()
        if feat in ("Building", "BuildingPart"):
            return cur
        cur = cur.parent
    return None


_CLOSING_VERTEX_EPS = 1e-6


def _dedupe_closing_vertex(verts: list) -> list:
    """Drop a trailing vertex that only repeats the first one.

    CityGML ``posList`` rings always repeat their first point as their
    last (a closed-ring convention); the importer carries that repeat
    through as a genuine extra mesh vertex rather than deduplicating it,
    so an "n-cornered" face can have n+1 entries in ``face.vertices``. Left
    in, that extra entry breaks the cyclic-rotation alignment in
    ``_best_alignment`` (it has no independent counterpart to rotate onto
    in the other loop), so it must be stripped before any comparison.
    """
    if len(verts) > 1 and (verts[0] - verts[-1]).length <= _CLOSING_VERTEX_EPS:
        return verts[:-1]
    return verts


def _world_verts(obj, face) -> list:
    mw = obj.matrix_world
    mesh = obj.data
    verts = [mw @ mesh.vertices[vi].co for vi in face.vertices]
    return _dedupe_closing_vertex(verts)


def _best_alignment(a_verts, b_verts):
    """Return ``(distance, delta)`` for the best-aligned correspondence
    between two closed vertex loops of equal length.

    The two loops may have been walked from a different starting vertex or
    in the opposite winding direction and still describe the same polygon,
    so every cyclic rotation and both directions are tried. ``distance`` is
    the max per-vertex gap under the winning alignment (0 when the loops
    are identical). ``delta`` is the average ``a_i - b_i`` under that same
    alignment - the rigid world-space translation that would move loop
    ``b`` onto loop ``a``.
    """
    n = len(a_verts)
    if n == 0 or n != len(b_verts):
        return math.inf, Vector((0.0, 0.0, 0.0))

    best_dist = math.inf
    best_delta = Vector((0.0, 0.0, 0.0))
    for do_reverse in (False, True):
        seq = list(reversed(b_verts)) if do_reverse else list(b_verts)
        for start in range(n):
            rotated = seq[start:] + seq[:start]
            diffs = [a - b for a, b in zip(a_verts, rotated)]
            dist = max(d.length for d in diffs)
            if dist < best_dist:
                best_dist = dist
                total = Vector((0.0, 0.0, 0.0))
                for d in diffs:
                    total += d
                best_delta = total / n
    return best_dist, best_delta


def _wall_interior_ring_faces(wall_obj):
    """Yield ``(face_index, world_verts)`` for every ``gml:interior``-ring
    face owned by ``wall_obj`` itself. Identified the same way
    ``io/reader/materials.py`` marks them at import time: the face's
    material has ``Interior=True`` (``ExteriorPolyId`` there points at one
    of the wall's *own* polygons, distinguishing a wall's own ring from a
    Window's internal frame ring, which also sets ``Interior=True`` but on
    the Window's own object/material - see ``_opening_candidate_faces``)."""
    mesh = wall_obj.data
    if mesh is None:
        return
    materials = mesh.materials
    for face in mesh.polygons:
        mat = materials[face.material_index] if 0 <= face.material_index < len(materials) else None
        if mat is None or not mat.get("Interior"):
            continue
        yield face.index, _world_verts(wall_obj, face)


def _opening_candidate_faces(opening_obj):
    """Yield ``(face_index, world_verts)`` for every face of a Window
    opening object that could be the counterpart of a wall's interior
    ring - i.e. every face of the opening's own mesh.

    The Window's own internal "frame reveal" ring (open question 2 - also
    ``Interior=True``, but with ``ExteriorPolyId`` pointing at the
    *opening's own* polygon, not the wall's) is deliberately not excluded:
    it is small and concentric to the Window's outward face, so it never
    wins the nearest-distance comparison against a wall's much larger hole
    outline. Filtering it out would require re-deriving polygon ownership
    to defend against a case that never changes the winning match."""
    mesh = opening_obj.data
    if mesh is None:
        return
    for face in mesh.polygons:
        yield face.index, _world_verts(opening_obj, face)


class RingOpeningPair(NamedTuple):
    """One wall interior-ring face paired with the Window opening face it
    should coincide with. ``delta`` is the world-space vector that moves
    the opening's matched vertices onto the wall ring's vertices; its
    negation moves the ring onto the opening."""

    wall: "bpy.types.Object"
    ring_face_index: int
    opening: "bpy.types.Object"
    opening_face_index: int
    distance: float
    delta: Vector

    @property
    def in_sync(self) -> bool:
        return self.distance <= RING_OPENING_SYNC_TOLERANCE_M


def find_ring_opening_pairs(building_obj) -> list:
    """Pair every WallSurface interior ring under ``building_obj`` with its
    nearest child Window opening face, restricted to Windows whose
    ``filling_parent_surface_id`` names that specific wall. Doors are never
    candidates (see module docstring). A wall with no Window children, or
    no interior ring, contributes nothing - nothing to pair, nothing to
    flag. When more than one Window shares a wall, pairing is a greedy
    nearest-distance assignment: correctly-paired (in-sync) rings/openings
    are near-zero distance and always win their row/column before any
    spurious cross-window match is considered.
    """
    children = _collect_semantic_children(building_obj)
    walls = [c for c in children if _is_boundary_surface(c)]
    windows = [c for c in children if _is_window_opening(c)]

    pairs: list[RingOpeningPair] = []
    for wall in walls:
        wall_gml_id = str(wall.get("gml_id") or "").strip()
        if not wall_gml_id:
            continue
        candidates = [
            w for w in windows
            if str(w.get("filling_parent_surface_id") or "").strip() == wall_gml_id
        ]
        ring_faces = list(_wall_interior_ring_faces(wall))
        if not ring_faces or not candidates:
            continue

        opening_faces = []
        for opening in candidates:
            for face_idx, verts in _opening_candidate_faces(opening):
                opening_faces.append((opening, face_idx, verts))
        if not opening_faces:
            continue

        scored = []
        for ring_idx, (_ring_face_index, ring_verts) in enumerate(ring_faces):
            for opening, face_idx, verts in opening_faces:
                dist, delta = _best_alignment(ring_verts, verts)
                scored.append((dist, ring_idx, opening, face_idx, delta))
        scored.sort(key=lambda t: t[0])

        used_rings = set()
        used_openings = set()
        for dist, ring_idx, opening, face_idx, delta in scored:
            if ring_idx in used_rings or id(opening) in used_openings:
                continue
            used_rings.add(ring_idx)
            used_openings.add(id(opening))
            pairs.append(
                RingOpeningPair(
                    wall=wall,
                    ring_face_index=ring_faces[ring_idx][0],
                    opening=opening,
                    opening_face_index=face_idx,
                    distance=dist,
                    delta=delta,
                )
            )

    return pairs


def check_ring_opening_sync(building_obj) -> list:
    """Return every desynced ``RingOpeningPair`` under ``building_obj`` -
    empty if fully in sync (or if there is nothing to check)."""
    return [p for p in find_ring_opening_pairs(building_obj) if not p.in_sync]


def sync_ring_to_opening(pair: RingOpeningPair) -> None:
    """Keep the wall's ring where it is; move the *whole* Window object
    (a rigid translation, since a moved window keeps its own shape) so its
    matched face lands back on the ring."""
    opening = pair.opening
    from mathutils import Matrix

    opening.matrix_world = Matrix.Translation(pair.delta) @ opening.matrix_world


def sync_opening_to_ring(pair: RingOpeningPair) -> None:
    """Keep the Window where it is; recut the wall's ring face vertices so
    they land back on the Window's matched face. Only that one ring face's
    vertices move - the wall's exterior boundary is untouched, matching
    decision 5 (rings are stored, never derived, and a wall keeps its own
    rings)."""
    wall = pair.wall
    mesh = wall.data
    face = mesh.polygons[pair.ring_face_index]

    # pair.delta moves the opening onto the ring (ring - opening); moving
    # the ring onto the opening is therefore the negated vector, converted
    # from a world-space direction into the wall's local mesh space (mesh
    # vertex coordinates are local; only the linear part of matrix_world
    # applies to a direction, never its translation).
    local_delta = wall.matrix_world.inverted().to_3x3() @ (-pair.delta)

    for vi in face.vertices:
        mesh.vertices[vi].co = mesh.vertices[vi].co + local_delta
    mesh.update()
