# Ticket 03 fixtures — expected resolver verdicts

**Fixtures:**
- `test_files/Building/SemanticHierarchy_Installations_LoD3_CityGML2.gml`
- `test_files/Building/SemanticHierarchy_Installations_LoD3_CityGML3.gml`

Both are a single minimal `bldg:Building` (one wall, no rooms) with five
`BuildingInstallation` children exercising the resolver's priority chain
(`shared/semantic_types.py`, ticket 02). The two files are structurally
identical except for the schema-mandated differences: v2 wraps installations
as `bldg:outerBuildingInstallation` and places them before the wall's
`bldg:boundedBy` in document order (`AbstractBuildingType` sequence); v3
wraps them as `bldg:buildingInstallation` and places them after the wall's
`boundary` (v3's `core:AbstractConstructionType`/`bldg:BuildingType`
sequence). `bldg:class`/`bldg:function` also sit on opposite sides of the
geometry element between the two schema versions (v2: before geometry; v3:
after geometry, following `con:AbstractInstallationType`'s extension order).
Both files were schema-validated with `xmllint --schema` against
`Schema/citygml_2/building/2.0/building.xsd` and
`Schema/citygml_3/building/3.0/building.xsd` respectively (with only the
external `xAL`/`core`/`construction` imports pointed at the schema's own
already-bundled local copies to work around sandboxed network access — the
CityGML content itself is unmodified).

`5010` (Balcony) and `5030` (Chimney) are this project's own local codelist
codes for `BuildingInstallation` class/function/usage, defined in
`shared/semantic_types.py` (`INSTALLATION_CLASS_CODES` /
`INSTALLATION_FUNCTION_CODES` / `INSTALLATION_USAGE_CODES`). CityGML does not
ship a fixed enumeration for these elements (they are `gml:CodeType`, a free
string plus an optional `codeSpace`), so there is no external authority to
defer to — do not confuse these codes with `shared/codelists.py`'s
`BUILDING_CLASS`/`BUILDING_FUNCTION`, which describe the *Building* itself
and use an unrelated numbering range (the Railway LoD3 fixture's
`<bldg:function>2480</bldg:function>` is one of those, on the Building, not
on either chimney — see `docs/agent/2026-07-16-semantic-hierarchy-investigation.md`
§1.2/§1.5 for why that number is not a Chimney signal).

| `gml:id` (suffix `_V2`/`_V3` dropped) | Signal | Expected `cgml_semantic_type` | Expected `cgml_subtype_origin` | Rung |
|---|---|---|---|---|
| `SEMHIER_INST_CLASS_BALCONY` | `bldg:class = 5010` | `Balcony` | `class` | 2 |
| `SEMHIER_INST_FUNCTION_CHIMNEY` | `bldg:function = 5030` | `Chimney` | `function` | 3 |
| `SEMHIER_INST_NAME_BALCONY` | `gml:name = "Balcony 1"`, no class/function/usage | `Balcony` | `name` | 6 |
| `SEMHIER_INST_BARE` | none — no class/function/usage/name at all | `BuildingInstallation` | `generic` | 7 |
| `SEMHIER_INST_CONFLICT_FUNCTION_BEATS_NAME` | `bldg:function = 5030` **and** `gml:name = "Balcony 1"` | `Chimney` | `function` | 3 beats 6 |

`SEMHIER_INST_CLASS_BALCONY` and `SEMHIER_INST_FUNCTION_CHIMNEY` each carry a
deliberately non-matching `gml:name` ("Installation A"/"Installation B") so
their verdict can only come from the rung under test, not a name fallback
that happens to agree.

Verified two ways, both passing:
1. Pure-Python: `shared/semantic_types.py`'s `resolve_semantic_type` called
   directly against each installation's `class`/`function`/`usage`/`name` as
   parsed by `xml.etree.ElementTree` — no Blender required. See the
   `test_installation_codelist_codes_resolve_through_class_and_function`
   fixture-adjacent assertions in
   `scripts/tests/unit/test_semantic_types.py` for the codelist codes
   themselves; this doc's table is the source of truth for the fixtures.
2. `xmllint --noout --schema` against the real `building.xsd` for each
   schema version (see above).

Ticket 04 wires the resolver into both readers; at that point these
fixtures should also be asserted through a real headless import (each
installation becomes a Blender object with `cgml_semantic_type` /
`cgml_subtype_origin` set to the values in the table above).
