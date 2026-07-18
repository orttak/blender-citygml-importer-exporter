# 18 — Validate ticket 11's CityGML 2 semantic export with real xmllint

**Parent plan:** `docs/agent/semantic-hierarchy/README.md`

**Type:** Test hardening

**Status:** done — see `docs/agent/semantic-hierarchy/18-final-report.md`

## Problem

Ticket 11 (CityGML 2 exporter, object-driven) has the acceptance criterion:

> Output validates against the CityGML 2 schema.

That criterion was reported green, but the ticket-11 XSD test relies on the
exporter's `xsd_validate` toggle, which — as ticket 13 later discovered — only
runs the add-on's internal semantic-rule checker, not real XSD compilation.
Real `xmllint --schema` failed on the multi-face Chimney (the ticket 16 bug).

Ticket 16 has since fixed that bug, so the semantic CityGML 2 export path
should now pass genuine XSD validation. This ticket locks that in: it replaces
the weak validator in ticket 11's coverage with real `xmllint` and confirms
green, so the criterion is proven by the right tool rather than a proxy.

## Expected behavior

The CityGML 2 semantic-object export produced by ticket 11's scenario passes
real `xmllint --schema` validation against the vendored CityGML 2 schemas,
asserted by an automated headless test (not the internal semantic-rule
checker).

## Relevant code paths

- Ticket 11's headless XSD test (`scripts/headless/test_ticket11_xsd.py`).
- The real `xmllint` validation harness used by ticket 16's regression.
- The exporter's `xsd_validate` toggle — understand it, but do not rely on it
  as the validation oracle here.

## Acceptance criteria

- [x] Ticket 11's XSD coverage invokes real `xmllint --schema`, not the
      internal semantic-rule checker.
- [x] The CityGML 2 semantic-object export for the ticket 11 fixture passes
      `xmllint` with exit code 0; the exact command and exit code are recorded.
- [x] Runs green with `use_semantic_objects=True` and `False`.
- [x] If any fixture still fails real validation, it is called out explicitly
      and distinguished from the (now-fixed) ticket 16 defect.

## Regression boundaries

- Do not change exporter behavior — this is test hardening only. If real
  validation surfaces a new defect, stop and file a separate bug ticket.
- Do not remove the internal semantic-rule checker where it is used for other
  purposes; only stop using it as the schema-validation oracle here.

**Blocked by:** None — ticket 16 (the underlying fix) is already merged.
