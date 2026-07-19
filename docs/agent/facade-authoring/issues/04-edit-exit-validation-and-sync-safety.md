# 04 — Edit-exit validation & Sync safety

**What to build:** Automatic, change-directed opening/ring integrity on leaving
Edit Mode — never a blind one-direction Sync. A mode-change handler snapshots the
opening/ring geometry on Edit-Mode **entry**, diffs it on **exit**, and acts by
which side changed: opening-only → auto Sync Opening→Ring; ring-only → auto Sync
Ring→Opening; neither → no-op; both/ambiguous → **halt and ask** which side is
authoritative (no silent guess). The pairing key is the **opening link (D2)**,
consistent with the exporter; vertex identity is the legacy fallback only for
link-less imported openings. Scope is strictly local — the diff runs only when the
edited object is an opening fill or a wall carrying opening-ring metadata; never a
full-model scan. Two explicit commands cover wider checks
(validate-all-openings-in-building, validate-scene-before-export).

**Blocked by:** 03 (needs authored openings to validate on edit-exit).

**Status:** ready-for-agent

- [ ] On Edit-Mode entry the handler snapshots opening/ring state for the edited object(s); on exit it diffs entry-vs-current.
- [ ] Opening-only change auto-runs Sync Opening→Ring; ring-only change auto-runs Sync Ring→Opening; no relevant change is a no-op.
- [ ] Both-changed / ambiguous halts and prompts for the authoritative side — it never guesses a direction.
- [ ] Pairing uses the opening-link id first, vertex-identity only as legacy fallback — the same key the exporter uses.
- [ ] Editing an unrelated object (GroundSurface, opening-less RoofSurface, other) is an immediate no-op with no full-model scan.
- [ ] Two explicit validate commands exist (active building; whole scene) separate from the automatic local handler.
- [ ] Tests cover each branch (opening-only, ring-only, neither, both) and the no-op-on-unrelated-edit case.
