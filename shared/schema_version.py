"""Central CityGML schema-version classification helpers."""

from __future__ import annotations


def _normalized_version(version: object) -> str:
    """Return a safely normalized version string."""
    try:
        return str(version or "").strip()
    except Exception:
        return ""


def is_citygml3(version: object) -> bool:
    """Return whether ``version`` denotes a CityGML 3.x schema."""
    return _normalized_version(version).startswith("3")


def is_citygml2(version: object) -> bool:
    """Return whether ``version`` denotes a CityGML 2.x schema."""
    return _normalized_version(version).startswith("2")


def is_citygml2_0(version: object) -> bool:
    """Return whether ``version`` is exactly the legacy CityGML 2.0 value."""
    return version == "2.0"
