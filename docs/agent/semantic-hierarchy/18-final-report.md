# Ticket 18 — Final report: real xmllint validation for ticket 11's CityGML 2 export

**Ticket:** `docs/agent/semantic-hierarchy/issues/18-citygml2-real-xmllint-validation.md`
**Branch:** `agent/semantic-hierarchy-14-lod-export-policy` (continued)
**Status:** Done — real `xmllint --schema` coverage added and green; no exporter change.

## 1. What this ticket locks in

Ticket 11's acceptance criterion "output validates against the CityGML 2
schema" was previously asserted only through the exporter's `xsd_validate`
toggle. Ticket 13 established that toggle is not a real schema oracle, and
ticket 16 fixed the one genuine schema-structural defect (multi-face
`BuildingInstallation` emitting one `lod{N}Geometry` per face). This ticket
proves the criterion with the right tool: real `xmllint --schema` against the
vendored CityGML 2 XSDs, driven by an automated headless test. It is **test
hardening only** — no exporter behaviour changed.

## 2. Why the built-in toggle is not the oracle

Running the ticket 11 export with `xsd_validate=True` prints:

```
[CityGML 2.0] Structure Check: OK
[CityGML 2.0] XSD Validation: XSD-Validierung fehlgeschlagen:
Zeile 2: Element '{http://www.opengis.net/citygml/2.0}CityModel':
No matching global declaration available for the validation root.
```

Two separate phases, neither usable as a schema oracle here:

- **Structure Check** — the internal semantic-rule checker
  (`io/writer/helpers.py::validate_semantic_rules`), not XSD compilation.
- **XSD Validation** — genuinely attempts lxml validation but is broken for
  CityGML 2: the vendored profile schema imports thematic modules yet never
  declares `core:CityModel`, so it rejects *every* file at the root (the
  pre-existing ticket 11 infra bug). It would fail even on schema-valid output.

## 3. The harness (committed, reproducible)

`scripts/headless/xmllint_v2/`

- `wrapper_v2.xsd` — a single schema entry point that `<xs:import>`s the three
  modules real exporter output always mixes: `building` + `appearance` +
  `generics`. `cityGMLBase.xsd` (declares `core:CityModel`) and the GML 3.1.1
  base are pulled in transitively over plain `http` by `building.xsd`.
  `schemaLocation`s are relative to the wrapper file, so xmllint resolves them
  identically regardless of working directory.
- `catalog.xml` — redirects the unreachable OASIS xAL import
  (`http://docs.oasis-open.org/election/external/xAL.xsd`) to the vendored
  `Schema/citygml_2/xAL/xAL.xsd`. Passed via `XML_CATALOG_FILES`.
- `README.md` — motivation, requirements, run recipes.

Ticket 16 validated with the same recipe but built the wrapper/catalog ad hoc
in a probe dir; this ticket commits them so the coverage is permanent.

## 4. The automated test

`scripts/headless/test_ticket18_xmllint_validation.py` runs under Blender:
imports the ticket 11 fixture (`Railway_Scene_LoD3_CityGML2_Building_only.gml`),
exports back to CityGML 2 with `use_semantic_objects` **True and False**, then
shells out to the host `xmllint` via `subprocess` for each output. It sets
`XML_CATALOG_FILES`, prints the exact command and exit code, and asserts exit
`0`. `xsd_validate` is deliberately left off — this test is the oracle. If a
future failure mentions `lod2Geometry`, it flags a possible regression of the
ticket 16 defect so it is not mistaken for a new bug.

`test_ticket11_xsd.py` keeps its (weak) toggle drive but now carries a docstring
pointing at this test as the authoritative XSD oracle.

## 5. Verification

Recorded runs (Blender 5.2.0 headless; xmllint from libxml2 21309; network over
`http`):

```
[ticket18][semantic-on]  command: XML_CATALOG_FILES=.../catalog.xml xmllint --noout \
  --schema .../wrapper_v2.xsd .../ticket11_semantic-on.gml
[ticket18][semantic-on]  xmllint exit code: 0   → "... validates"
[ticket18][semantic-off] xmllint exit code: 0   → "... validates"
RESULT: PASSED
```

- **Oracle bites**: injecting one illegal `<bldg:bogusElement/>` into the
  otherwise-valid output makes the same command exit `3` ("This element is not
  expected") — the harness is a genuine schema check, not a false pass.
- **Regressions inert** (test hardening only): `test_ticket11_v2_exporter.py`
  → `[ALL PASS]`; `test_ticket16_multiface_installation.py` → `RESULT: PASSED`.

## 6. Acceptance criteria

| Criterion | Status |
|---|---|
| Ticket 11's XSD coverage invokes real `xmllint --schema`, not the internal checker | ✅ new test; old test annotated to defer to it |
| CityGML 2 semantic export passes `xmllint` exit 0; command + exit code recorded | ✅ §5 (printed by the test) |
| Green with `use_semantic_objects` True and False | ✅ both exit 0 |
| Any still-failing fixture called out and distinguished from the ticket 16 defect | ✅ no failures; the test carries an explicit ticket-16-signature check for future runs |

## 7. Regression boundaries honoured

No exporter behaviour changed — only test scripts, a committed schema
wrapper/catalog, and docs were added. The internal semantic-rule checker is
untouched where it is used elsewhere; this ticket only stops treating it as the
schema-validation oracle for the CityGML 2 semantic export. No new defect
surfaced, so no separate bug ticket was needed.

## 8. Reproduce

```bash
SP=/tmp/cgml-probe-18
mkdir -p "$SP/bscripts/addons"
ln -sfn "$PWD" "$SP/bscripts/addons/citygml_importer_exporter"
BLENDER_USER_SCRIPTS=$SP/bscripts blender --background --factory-startup \
  --python scripts/headless/test_ticket18_xmllint_validation.py -- "$SP/out"
```
