# 09 — MVP integration & release validation

**What to build:** The MVP release gate. Verify that Window, Door, and Balcony are
all authorable through the Edit-Mode right-click workflow, Semantic Stamp works for
all three, edit-exit validation and the N-panel inspector are wired in, and the
whole set round-trips cleanly. This is the integrate-and-verify ticket that
promises "green" for the MVP release boundary (Window + Door + Balcony + Stamp +
edit-exit validation + N-panel). Chimney is explicitly out of scope here.

**Blocked by:** 04, 05, 06, 07, 08.

**Status:** ready-for-agent

- [ ] The Edit-Mode face menu offers Draw Window, Draw Door, Draw Balcony, and Start Stamp (no Chimney) and every item works end-to-end.
- [ ] A full round-trip matrix (import → author each kind → export → re-import) passes for CityGML 2.0 and 3.0 and preserves the opening link.
- [ ] Stamping each supported kind exports the expected polygon count (N→N).
- [ ] Edit-exit validation fires correctly across the authored elements, and the N-panel shows correct metrics/semantics/validity for each.
- [ ] The xmllint harness validates all exported MVP scenarios.
