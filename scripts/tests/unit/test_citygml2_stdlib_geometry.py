import importlib.util
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = "citygml2_stdlib_geometry_under_test"


def load_geometry_module():
    sys.modules.setdefault("bpy", types.ModuleType("bpy"))
    sys.modules.setdefault("bmesh", types.ModuleType("bmesh"))

    packages = {
        PACKAGE: ROOT,
        f"{PACKAGE}.io_v2": ROOT / "io_v2",
        f"{PACKAGE}.io_v2.reader": ROOT / "io_v2" / "reader",
        f"{PACKAGE}.shared": ROOT / "shared",
    }
    for name, path in packages.items():
        module = sys.modules.get(name)
        if module is None:
            module = types.ModuleType(name)
            sys.modules[name] = module
        module.__path__ = [str(path)]

    module_name = f"{PACKAGE}.io_v2.reader.geometry"
    spec = importlib.util.spec_from_file_location(
        module_name,
        ROOT / "io_v2" / "reader" / "geometry.py",
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_build_geometry_accepts_stdlib_elementtree_elements():
    geometry = load_geometry_module()
    root = ET.fromstring(
        """
        <core:CityModel
            xmlns:core="http://www.opengis.net/citygml/2.0"
            xmlns:gml="http://www.opengis.net/gml"
            xmlns:bldg="http://www.opengis.net/citygml/building/2.0">
            <core:cityObjectMember>
                <bldg:Building gml:id="b1">
                    <bldg:boundedBy>
                        <bldg:WallSurface gml:id="wall1">
                            <bldg:lod2MultiSurface>
                                <gml:MultiSurface>
                                    <gml:surfaceMember>
                                        <gml:Polygon gml:id="poly1">
                                            <gml:exterior>
                                                <gml:LinearRing>
                                                    <gml:posList>
                                                        0 0 0 1 0 0 1 1 0 0 1 0 0 0 0
                                                    </gml:posList>
                                                </gml:LinearRing>
                                            </gml:exterior>
                                        </gml:Polygon>
                                    </gml:surfaceMember>
                                </gml:MultiSurface>
                            </bldg:lod2MultiSurface>
                        </bldg:WallSurface>
                    </bldg:boundedBy>
                </bldg:Building>
            </core:cityObjectMember>
        </core:CityModel>
        """
    )
    building = root.find(".//{http://www.opengis.net/citygml/building/2.0}Building")

    faces, verts, surf_labels, poly_attrs, surface_ids, ms_ids, cs_ids = geometry.build_geometry(
        building,
        "",
        (0.0, 0.0, 0.0),
        include_surface_attrs=True,
    )

    assert len(verts) == 4
    assert faces == [[0, 1, 2, 3]]
    assert surf_labels[0][0] == "WallSurface"
    assert surface_ids == {"poly1": "wall1"}
    assert poly_attrs == {}
    assert ms_ids == {}
    assert cs_ids == {}
