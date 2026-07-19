# 05 — N-panel LoD3 Element inspector

**What to build:** A context-sensitive N-sidebar panel that is the persistent
**inspection and parameter-editing** surface for the active LoD3 element — **not**
a Draw/Stamp entry point. When a Window / Door / Balcony / Chimney is the active
object, it shows only that element's relevant fields: metric (width, height,
depth, sill/wall-offset), semantic (element type, host surface, semantic parent),
and integrity (opening-link status, geometry validity). Editing a metric field
re-drives that element's placement geometry. When no LoD3 element is active, the
panel is empty/collapsed.

**Blocked by:** 03 (needs authored elements to inspect; validity/opening-link
status align with the checks formalized in 04 when present).

**Status:** ready-for-agent

- [ ] With a Window/Door/Balcony/Chimney active, the panel shows width, height, depth, sill/wall-offset, host surface, and semantic parent.
- [ ] The panel shows opening-link status (linked / legacy-linkless / unpaired) and geometry validity (in-sync / desynced / needs-validation).
- [ ] Editing a metric field re-drives the element's placement geometry through the same kernel path.
- [ ] The panel is context-sensitive: empty/collapsed when no LoD3 element is active; it never offers Draw or Stamp.
- [ ] The validity/opening-link readout is consistent with the edit-exit check and the exporter guard.
