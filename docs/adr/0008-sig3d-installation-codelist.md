---
status: accepted
---

# BuildingInstallation subtypes use the SIG3D codelist; local 5xxx codes become read-only legacy

## Context

`shared/semantic_types.py` carries a local codelist for BuildingInstallation
`class`/`function`/`usage` values (`5010` Balcony, `5020` Loggia, `5030`
Chimney, `5040` Dormer, `5050` Outside stairs, `5060` Antenna, `5070` Other).
Its own comment states the reason it exists: these elements are `gml:CodeType`
(free-form string plus optional `codeSpace`) in both CityGML 2 and 3, and the
standard itself ships no fixed enumeration for installation subtypes, so the
project invented one.

Two facts made this untenable while designing Balcony authoring:

1. **The project's own reference LoD3 generator disagrees.** `CitySmith`
   (`src/citysmith/semantics.py:32`) writes `bldg:function` `1000` for a
   balcony and `1030` for a chimney, citing the SIG3D codelist. Its fixtures
   (`test_files/Building/CitySmith/CS1_lod3_enhanced.gml`) are real files this addon is
   expected to read.
2. **Reading them today silently loses the subtype.** `resolve_semantic_type`
   deliberately consults only feature type, `class`, `function`, `usage` and
   the local codelist — `gen:stringAttribute` is explicitly never consulted
   (appearance ticket 01's strict policy). A `bldg:function` of `1000` matches
   nothing, so the balcony resolves to generic `BuildingInstallation`: no
   `Balcony` canonical type, no amber `CGML_Balcony` palette entry, no subtype
   round-trip.

The maintainer supplied the official SIG3D `BuildingInstallation_function`
list: balcony `1000`, winter garden `1010`, arcade `1020`, chimney `1030`,
tower `1040`, column `1050`, stairs `1060`, others `1070`.

At least eight tracked fixtures under `test_files/Building/` plus
`docs/agent/semantic-hierarchy/fixtures/03-balcony-chimney-expected-verdicts.md`
and `scripts/headless/test_ticket13_roundtrip_matrix.py` embed the local 5xxx
codes, and users have already exported files containing them.

## Decision

1. **Write SIG3D, read both.** Export writes only SIG3D codes. The resolver
   keeps `5010`/`5020`/`5030` as **read-only legacy aliases** so previously
   exported files, and the existing fixtures, still resolve to their canonical
   subtype. New fixtures cover the SIG3D read path; the existing fixtures are
   left in place and are now the legacy-path regression.

2. **Codes with no SIG3D counterpart are dropped from the write side.**
   `Dormer` and `Antenna` have no entry in the SIG3D list and are written as
   `1070` (others). `Loggia` likewise has no entry: it is written as `1000`
   (balcony), which is also what this project's resolver already concluded —
   `"loggia"` has always mapped to canonical type `Balcony`.

3. **`codeSpace` is written once its canonical URI is verified.** The URI is
   recorded as *pending verification*; no value is invented in the meantime.
   Today the addon writes a bare code with no `codeSpace`, which is what the
   standard permits but leaves the number contextless.

## Alternatives considered

- **Full migration** (rewrite fixtures to SIG3D, delete the 5xxx codes):
  a single clean list, but every file previously exported by this addon would
  re-import as generic `BuildingInstallation`. Rejected — a silent regression
  of user data to buy tidiness in a three-line lookup table.
- **Keep the local list and translate on the CitySmith boundary**: pushes the
  problem to one importer branch and leaves the addon writing codes no other
  tool understands. Rejected.
- **Consult `gen:stringAttribute name="type"`** (which CitySmith also writes):
  would have solved the read side without any codelist change, but reverses
  appearance ticket 01's strict policy — an arbitrary generic attribute could
  then decide a semantic subtype. Rejected; the strict policy is kept and only
  the set of recognized *codes* grows.

## Consequences

- `INSTALLATION_CLASS_CODES` / `INSTALLATION_FUNCTION_CODES` /
  `INSTALLATION_USAGE_CODES` become the eight SIG3D entries;
  `CANONICAL_TYPE_INSTALLATION_CODE` becomes `Balcony → 1000`,
  `Chimney → 1030`.
- `_CODE_MATCHES` gains an explicit legacy-alias table, separate from the
  active codelist, so the distinction between "what we write" and "what we
  still understand" is visible in the source rather than implied.
- Reading `test_files/Building/CitySmith/CS1_lod3_enhanced.gml` must yield canonical type
  `Balcony` for the `function=1000` installation — this is the acceptance
  fixture for the change.
- ADR 0004's authored-installation export path (`cgml_subtype_origin` absent
  ⇒ write a codelist value from `cgml_semantic_type`) is unchanged in shape;
  only the value it writes changes.
