# Blender Plugin: 3DCityDB / CityGML - Importer / Exporter
# Author: Virtual City Systems
# Year: 2026
"""
Schema-neutral semantic IR for a Building's boundary surfaces, openings,
installations and rings (ticket 05 of docs/agent/semantic-hierarchy).

This module is plain data plus a builder. It imports no ``bpy`` and no XML
library, and the tree it produces never carries a ``bldg:``/``con:`` element
name - only the neutral facts (canonical semantic type, schema-neutral
source role, schema version, verbatim source-element string for provenance).
Per-schema element names are a *rendering* concern for the writers in later
tickets (06/07/10/11), not a fact this IR stores.

Traversal and ring bookkeeping are written once here so two ~6,000-line
exporters don't grow their own, divergent copies - see
``docs/agent/semantic-hierarchy/README.md`` decision 8.

Ring ownership (plan decision 5, investigation section 1.3): an interior ring
is intrinsic to the polygon that owns it, not a function of that polygon's
children. ``SurfaceNode`` and ``OpeningNode`` therefore each carry their own
``rings`` tuple, populated straight from the object's stored ring records.
The builder never infers or copies a ring from a child object into its
parent, and never invents one - the RoofSurface/chimney-penetration case is a
ring on a surface with zero child openings.

Blender object contract the builder walks (duck-typed - see
``shared/lod_helpers.py`` for the same pattern applied to LoD bookkeeping):

- ``obj["gml_id"]`` - the feature's ``gml:id``.
- ``obj["cgml3_feature"]`` - existing, unchanged property (111 references
  across the repo) carrying the verbatim source feature type, e.g.
  ``"WallSurface"`` or ``"bldg:WallSurface"``. The IR strips any namespace
  prefix before storing it, since the IR itself must stay schema-neutral.
- ``obj["cgml_semantic_type"]`` / ``obj["cgml_source_role"]`` /
  ``obj["cgml_source_element"]`` / ``obj["cgml_schema_version"]`` /
  ``obj["cgml_subtype_origin"]`` - the ticket-04 property model, present on
  openings and installations.
- ``obj["cgml_hierarchy_model"]`` - on the Building, ``"semantic_objects"``
  or ``"legacy_mesh"`` (decision 9).
- ``obj["cgml_rings"]`` - optional, a JSON string or a plain list of
  ``{"ring_id": ..., "polygon_id": ...}`` records stored on the surface or
  opening that owns them. Never computed from children.
- ``obj["cgml_appearance_refs"]`` - optional, a JSON string or plain list of
  appearance ``gml:id`` strings referencing the object's geometry.
- ``obj["structure_part"]`` - optional. When present, ``"opening"`` and
  ``"installation"`` are trusted outright as an explicit classification -
  these are pre-existing values already set by the importers (e.g.
  ``io_v2/reader/importer.py`` lines 809/927). There is no explicit
  ``structure_part`` value for a boundary surface; those are always
  recognized by ``cgml3_feature`` (below).
- ``obj.children`` - child objects (parent edges the tree structure follows).
- ``obj.get(key, default)`` - custom-property lookup; any mapping-like or
  ``bpy_struct``-like object satisfies this.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Iterable, Mapping, Tuple

try:
    from .object_helpers import safe_get as _safe_get
except ImportError:  # Direct-file loading used by pure-Python unit tests.
    from shared.object_helpers import safe_get as _safe_get


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _strip_schema_prefix(value: Any) -> str:
    """Drop a ``bldg:``/``con:``/... namespace prefix, if present.

    The IR is schema-neutral (module docstring); a verbatim, prefixed source
    element name belongs in ``source_element`` for provenance, never here.
    """

    text = _text(value)
    if ":" in text:
        return text.split(":", 1)[1]
    return text


def _read_json_list(raw: Any) -> list:
    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            return []
        return list(parsed) if isinstance(parsed, (list, tuple)) else []
    if isinstance(raw, (list, tuple)):
        return list(raw)
    return []


def _iter_children(obj: Any) -> Iterable[Any]:
    try:
        return list(getattr(obj, "children", []) or [])
    except Exception:
        return []


# ---------------------------------------------------------------------------
# IR node types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RingNode:
    """A single interior boundary of a polygon, owned directly by its surface."""

    ring_id: str
    polygon_id: str = ""

    def to_dict(self) -> dict:
        return {"ring_id": self.ring_id, "polygon_id": self.polygon_id}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RingNode":
        return cls(
            ring_id=_text(data.get("ring_id")),
            polygon_id=_text(data.get("polygon_id")),
        )


@dataclass(frozen=True)
class OpeningNode:
    """A Window or Door surface, owned by exactly one boundary surface.

    Openings are themselves surfaces in CityGML (``_AbstractFillingSurface``)
    and so may own their own rings - the 15 rings found inside Window
    surfaces in the project fixture (investigation section 1.3, open
    question 2).
    """

    gml_id: str
    semantic_type: str
    source_role: str = ""
    source_element: str = ""
    schema_version: str = ""
    subtype_origin: str = ""
    appearance_refs: Tuple[str, ...] = ()
    rings: Tuple[RingNode, ...] = ()

    def to_dict(self) -> dict:
        return {
            "gml_id": self.gml_id,
            "semantic_type": self.semantic_type,
            "source_role": self.source_role,
            "source_element": self.source_element,
            "schema_version": self.schema_version,
            "subtype_origin": self.subtype_origin,
            "appearance_refs": list(self.appearance_refs),
            "rings": [ring.to_dict() for ring in self.rings],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "OpeningNode":
        return cls(
            gml_id=_text(data.get("gml_id")),
            semantic_type=_text(data.get("semantic_type")),
            source_role=_text(data.get("source_role")),
            source_element=_text(data.get("source_element")),
            schema_version=_text(data.get("schema_version")),
            subtype_origin=_text(data.get("subtype_origin")),
            appearance_refs=tuple(_text(v) for v in data.get("appearance_refs", []) or []),
            rings=tuple(RingNode.from_dict(r) for r in data.get("rings", []) or []),
        )


@dataclass(frozen=True)
class SurfaceNode:
    """A boundary surface (WallSurface, RoofSurface, GroundSurface, ...).

    Holds its own rings - including a ring with no corresponding opening,
    such as a chimney penetration in a RoofSurface - plus any openings it
    hosts. Rings are never derived from ``openings``; both are populated
    independently from stored data.
    """

    gml_id: str
    semantic_type: str
    schema_version: str = ""
    appearance_refs: Tuple[str, ...] = ()
    rings: Tuple[RingNode, ...] = ()
    openings: Tuple[OpeningNode, ...] = ()

    def to_dict(self) -> dict:
        return {
            "gml_id": self.gml_id,
            "semantic_type": self.semantic_type,
            "schema_version": self.schema_version,
            "appearance_refs": list(self.appearance_refs),
            "rings": [ring.to_dict() for ring in self.rings],
            "openings": [opening.to_dict() for opening in self.openings],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SurfaceNode":
        return cls(
            gml_id=_text(data.get("gml_id")),
            semantic_type=_text(data.get("semantic_type")),
            schema_version=_text(data.get("schema_version")),
            appearance_refs=tuple(_text(v) for v in data.get("appearance_refs", []) or []),
            rings=tuple(RingNode.from_dict(r) for r in data.get("rings", []) or []),
            openings=tuple(OpeningNode.from_dict(o) for o in data.get("openings", []) or []),
        )


@dataclass(frozen=True)
class InstallationNode:
    """A BuildingInstallation / IntBuildingInstallation, already resolved to
    a canonical subtype (``Balcony``, ``Chimney`` or generic
    ``BuildingInstallation``) by ``shared/semantic_types.py``.
    """

    gml_id: str
    semantic_type: str
    source_role: str = ""
    source_element: str = ""
    schema_version: str = ""
    subtype_origin: str = ""
    appearance_refs: Tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "gml_id": self.gml_id,
            "semantic_type": self.semantic_type,
            "source_role": self.source_role,
            "source_element": self.source_element,
            "schema_version": self.schema_version,
            "subtype_origin": self.subtype_origin,
            "appearance_refs": list(self.appearance_refs),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "InstallationNode":
        return cls(
            gml_id=_text(data.get("gml_id")),
            semantic_type=_text(data.get("semantic_type")),
            source_role=_text(data.get("source_role")),
            source_element=_text(data.get("source_element")),
            schema_version=_text(data.get("schema_version")),
            subtype_origin=_text(data.get("subtype_origin")),
            appearance_refs=tuple(_text(v) for v in data.get("appearance_refs", []) or []),
        )


@dataclass(frozen=True)
class BuildingNode:
    """Root of the tree: one Building (or BuildingPart) and everything it owns."""

    gml_id: str
    hierarchy_model: str = ""
    boundary_surfaces: Tuple[SurfaceNode, ...] = ()
    installations: Tuple[InstallationNode, ...] = ()

    def to_dict(self) -> dict:
        return {
            "gml_id": self.gml_id,
            "hierarchy_model": self.hierarchy_model,
            "boundary_surfaces": [s.to_dict() for s in self.boundary_surfaces],
            "installations": [i.to_dict() for i in self.installations],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "BuildingNode":
        return cls(
            gml_id=_text(data.get("gml_id")),
            hierarchy_model=_text(data.get("hierarchy_model")),
            boundary_surfaces=tuple(
                SurfaceNode.from_dict(s) for s in data.get("boundary_surfaces", []) or []
            ),
            installations=tuple(
                InstallationNode.from_dict(i) for i in data.get("installations", []) or []
            ),
        )


# ---------------------------------------------------------------------------
# Builder: walks a Blender object hierarchy, produces the IR
# ---------------------------------------------------------------------------

_RINGS_PROPERTY = "cgml_rings"
_APPEARANCE_REFS_PROPERTY = "cgml_appearance_refs"

_BOUNDARY_SURFACE_TYPES = {
    "wallsurface",
    "roofsurface",
    "groundsurface",
    "closuresurface",
    "outerceilingsurface",
    "outerfloorsurface",
    "clearanceshapesurface",
}

_OPENING_SEMANTIC_TYPES = {"window", "door"}
_OPENING_FEATURE_TYPES = {"window", "windowsurface", "door", "doorsurface"}
_INSTALLATION_SEMANTIC_TYPES = {"balcony", "chimney", "buildinginstallation"}
_INSTALLATION_FEATURE_TYPES = {"buildinginstallation", "intbuildinginstallation"}


def _read_rings(obj: Any) -> Tuple[RingNode, ...]:
    raw = _safe_get(obj, _RINGS_PROPERTY)
    return tuple(RingNode.from_dict(item) for item in _read_json_list(raw))


def _read_appearance_refs(obj: Any) -> Tuple[str, ...]:
    raw = _safe_get(obj, _APPEARANCE_REFS_PROPERTY)
    return tuple(_text(item) for item in _read_json_list(raw))


def _is_boundary_surface(obj: Any) -> bool:
    feature = _strip_schema_prefix(_safe_get(obj, "cgml3_feature")).lower()
    return feature in _BOUNDARY_SURFACE_TYPES


def _is_opening(obj: Any) -> bool:
    if _text(_safe_get(obj, "structure_part")) == "opening":
        return True
    semantic = _text(_safe_get(obj, "cgml_semantic_type")).lower()
    if semantic in _OPENING_SEMANTIC_TYPES:
        return True
    feature = _strip_schema_prefix(_safe_get(obj, "cgml3_feature")).lower()
    return feature in _OPENING_FEATURE_TYPES


def _is_installation(obj: Any) -> bool:
    # Deliberately narrower than "cgml_semantic_type is set" - that property
    # is also set on openings (Window/Door, see build_opening), so a lenient
    # any-value check would misclassify an opening-shaped object that ends up
    # as a direct child of the Building (outside its parent surface) as an
    # installation instead of leaving it unrecognized.
    if _text(_safe_get(obj, "structure_part")) == "installation":
        return True
    semantic = _text(_safe_get(obj, "cgml_semantic_type")).lower()
    if semantic in _INSTALLATION_SEMANTIC_TYPES:
        return True
    feature = _strip_schema_prefix(_safe_get(obj, "cgml3_feature")).lower()
    return feature in _INSTALLATION_FEATURE_TYPES


def build_opening(obj: Any) -> OpeningNode:
    """Build an :class:`OpeningNode` from a single Window/Door object."""

    semantic_type = _text(_safe_get(obj, "cgml_semantic_type")) or _strip_schema_prefix(
        _safe_get(obj, "cgml3_feature")
    )
    return OpeningNode(
        gml_id=_text(_safe_get(obj, "gml_id")),
        semantic_type=semantic_type,
        source_role=_text(_safe_get(obj, "cgml_source_role")),
        source_element=_text(_safe_get(obj, "cgml_source_element")),
        schema_version=_text(_safe_get(obj, "cgml_schema_version")),
        subtype_origin=_text(_safe_get(obj, "cgml_subtype_origin")),
        appearance_refs=_read_appearance_refs(obj),
        rings=_read_rings(obj),
    )


def build_surface(obj: Any) -> SurfaceNode:
    """Build a :class:`SurfaceNode` from a single boundary-surface object."""

    openings = tuple(
        build_opening(child) for child in _iter_children(obj) if _is_opening(child)
    )
    return SurfaceNode(
        gml_id=_text(_safe_get(obj, "gml_id")),
        semantic_type=_strip_schema_prefix(_safe_get(obj, "cgml3_feature")),
        schema_version=_text(_safe_get(obj, "cgml_schema_version")),
        appearance_refs=_read_appearance_refs(obj),
        rings=_read_rings(obj),
        openings=openings,
    )


def build_installation(obj: Any) -> InstallationNode:
    """Build an :class:`InstallationNode` from a single installation object."""

    semantic_type = _text(_safe_get(obj, "cgml_semantic_type")) or _strip_schema_prefix(
        _safe_get(obj, "cgml3_feature")
    )
    return InstallationNode(
        gml_id=_text(_safe_get(obj, "gml_id")),
        semantic_type=semantic_type,
        source_role=_text(_safe_get(obj, "cgml_source_role")),
        source_element=_text(_safe_get(obj, "cgml_source_element")),
        schema_version=_text(_safe_get(obj, "cgml_schema_version")),
        subtype_origin=_text(_safe_get(obj, "cgml_subtype_origin")),
        appearance_refs=_read_appearance_refs(obj),
    )


def build_semantic_tree(building_obj: Any) -> BuildingNode:
    """Walk ``building_obj``'s children and produce the schema-neutral IR.

    ``building_obj`` and its descendants only need to satisfy the duck-typed
    contract documented in the module docstring - a real ``bpy.types.Object``
    qualifies, and so does a plain stub used in unit tests.
    """

    boundary_surfaces = []
    installations = []

    for child in _iter_children(building_obj):
        if _is_boundary_surface(child):
            boundary_surfaces.append(build_surface(child))
        elif _is_installation(child):
            installations.append(build_installation(child))

    return BuildingNode(
        gml_id=_text(_safe_get(building_obj, "gml_id")),
        hierarchy_model=_text(_safe_get(building_obj, "cgml_hierarchy_model")),
        boundary_surfaces=tuple(boundary_surfaces),
        installations=tuple(installations),
    )
