import importlib.util
import os

import bpy


DEFAULT_ADDON_MODULES = (
    # How Blender names the add-on when installed as an extension, which is how it is
    # shipped and how its lxml/pyproj wheels get loaded.
    "bl_ext.user_default.citygml_importer_exporter",
    "citygml_importer_exporter",
    "blender_citygml_importer_exporter",
)


def addon_module_candidates() -> tuple[str, ...]:
    override = os.environ.get("ADDON_MODULE", "").strip()
    if override:
        return (override,)
    return DEFAULT_ADDON_MODULES


def ensure_addon_enabled() -> tuple[bool, str]:
    for candidate in addon_module_candidates():
        if candidate in bpy.context.preferences.addons:
            return True, candidate

        if importlib.util.find_spec(candidate) is None:
            continue

        try:
            bpy.ops.preferences.addon_enable(module=candidate)
        except Exception as exc:
            return False, f"addon_enable failed for {candidate}: {exc}"

        if candidate in bpy.context.preferences.addons:
            return True, candidate

    return False, "No known add-on module is installed or importable"
