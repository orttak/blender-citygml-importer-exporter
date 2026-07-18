# 19 — Cover the second CityGML 3 opening spelling with a fixture

**Parent plan:** `docs/agent/semantic-hierarchy/README.md`

**Type:** Test coverage

**Status:** done

## Problem

Ticket 06 (CityGML 3 importer explode) is required to handle both opening
spellings the schema permits:

> Both `con:fillingSurface`/`WindowSurface` and `con:filling`/`con:Window`
> spellings.

The `con:filling`/`con:Window` spelling is supported by the existing
`_FILLING_TAGS` handling, but only the `WindowSurface` spelling has a
fixture/test. The second spelling is therefore supported but not
independently proven, leaving a silent-regression gap.

## Expected behavior

An automated headless test explodes a CityGML 3 Building whose openings use
the `con:filling`/`con:Window` spelling and asserts the openings are exploded
and parented correctly, matching the behavior already proven for the
`con:fillingSurface`/`WindowSurface` spelling.

## Relevant code paths

- The opening/filling tag handling (`_FILLING_TAGS`, `fillingSurface`
  labeling) in the CityGML 3 geometry reader.
- The ticket 06 explode path and its existing fixtures/tests.

## Acceptance criteria

- [x] A fixture (or extended existing fixture) exercises the
      `con:filling`/`con:Window` spelling.
      (`test_files/Building/AltOpeningSpelling_LoD3_CityGML3.gml`)
- [x] A headless test asserts openings using that spelling explode into the
      correct opening objects, parented to the correct WallSurface, with the
      expected counts.
      (`scripts/headless/test_ticket19_alt_opening_spelling.py`)
- [x] The test fails if `con:filling`/`con:Window` support is removed, proving
      it is genuinely covered. (Verified by temporarily emptying `_FILLING_TAGS`
      in `io/reader/geometry.py`: the Window/Door no longer explode and the
      test fails on the opening-count assertion.)
- [x] Existing ticket 06 regressions remain green
      (`scripts/headless/test_semantic_explode.py` still `[ALL PASS]`).

## Regression boundaries

- Do not change importer behavior — this is coverage only. If the second
  spelling turns out to be mishandled, file a separate bug ticket.

**Blocked by:** None — can start immediately.
