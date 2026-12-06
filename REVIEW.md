# Phase 0 review — feasibility and licence gate

**Decision:** Request approval for `v0.1.0` as a phase-0 research and tooling milestone only. It does not ship a mixer, a dataset, or a native build.

| Requirement | Independent verification | Deliverable |
| --- | --- | --- |
| R-009 | `phasecheck` found one explicit verdict for each of the 33 capabilities, checked local links, and confirmed that the report distinguishes observed licence evidence from unresolved claims. | [Feasibility](research/feasibility.md), [source survey](research/landscape.md), [upstream evidence](research/upstream-sources.md) |
| R-010 | `gatecheck` exercised the CLI on one generated 23-byte fixture and the real manifest. It confirmed deterministic documentation generation and fail-closed rejection for unsupported or inconsistent licence metadata and a checksum mismatch. | [Manifest](data/manifest.json), [gate](tools/manifest_gate.py), [licences](LICENSES.md), [attribution](ATTRIBUTION.md) |

**Main limitation:** Eleven data sources were surveyed; zero were verified usable against the target of at least three. The real manifest contains no admitted items, and no audio was downloaded. This verifies the licence gate, not the availability or fitness of real-world data. SoundFile and pyloudnorm evidence concerns their code; it does not clear bundled libraries or model weights for distribution. PyInstaller licence evidence remains unresolved in the ledger.

**Phase 1 handoff:** Start with generated, labelled fixtures and reuse the existing policy gate in the acquisition pipeline. Real-data testing depends on separately admitting specific items with exact licence and integrity evidence. Synthetic tests do not establish real-world accuracy. Native packaging and platform smoke tests are also still outstanding. No listening pack applies to this documentation-and-policy phase.
