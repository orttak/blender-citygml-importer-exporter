# 06 — Draw Door + geometry-decided topology

**What to build:** Draw Door through the same Edit-Mode gesture and the same
placement kernel, with topology decided by geometry (ADR 0004 D3): a door reaching
the wall's lower edge is an **exterior-ring notch** (unpaired, single-sided, via an
`ExteriorNotchStrategy`); a floating door is an **interior ring + fill** (paired,
like a Window). A user override toggle forces either topology, and the redo panel
shows which topology was chosen (mitigates the tolerance-band misclassification
risk).

**Blocked by:** 03 (reuses the Draw UI + kernel; adds the notch strategy).

**Status:** ready-for-agent

- [ ] "Draw Door" appears on the Edit-Mode face menu and places a door via `place_semantic_element`.
- [ ] A door reaching the wall's lower edge becomes an exterior-ring notch (unpaired, no wall sliver); a floating door becomes an interior ring + fill.
- [ ] A user override toggle forces notch-vs-ring; the chosen topology is shown in the native F9 redo panel.
- [ ] Both topologies export valid to CityGML 2.0 and 3.0 with correct opening/boundary relations.
- [ ] Tests cover the ground-vs-floating classifier and both export topologies.
