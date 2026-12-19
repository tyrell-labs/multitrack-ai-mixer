# Multitrack AI Mixer — staged plan

Goal: an offline-first, cross-platform companion to Logic Pro that turns aligned stems and user intent into editable track chains, rendered mixes/masters, and a reproducible Logic stock-plugin recipe. Start with phase 0, not product implementation. REQUIREMENTS.md is authoritative; use spec v0.7 and its mockup for detail.

| Phase | Deliverables and gate | Expected specialists | Provisional ceiling (project USD) |
| --- | --- | --- | ---: |
| 0 | R-009: per-capability verdict, cost, data sufficiency, licensed prior art, and cloud feasibility. Survey ≥10 data sources and identify ≥3 usable or report the shortfall. R-010: item-level manifest plus licence gate and generated licence/attribution docs; verify rejection and regeneration. | Research first, then data/build and independent evaluation | 3 |
| 1 | R-011–R-016, R-030: gated acquisition, deterministic labelled fixture generation, optional labelled separation, mixed-format loading, instrument accuracy and reproducible numeric descriptors; 30-session check and actual native build smoke evidence with checksums/formula. | Data acquisition/fixtures, analysis builder, packaging/evaluation | 7 |
| 2 | R-017–R-019, R-021, R-026–R-027, R-029, R-036–R-038, R-041: deterministic mix/master and Logic plan, manual CLI and local UI, A/B pack, persistent excerpt/approval workflow, respect policy; test clipping, tonal/masking gains, loudness/true peak, excerpt timing and full-render parity against the specified thresholds. | Audio/DSP, CLI/local UI build, evaluation | 10 |
| 3 | R-020, R-022–R-025, R-039–R-040: targeting, offline bilingual validated edits and exact undo, album profiles/report, rough-mix estimation and processed-track detection; test held-out targeting, known levels/pan, and false positives. | Audio/data, app builder, evaluation | 5 |
| 4 | R-032–R-035: restoration benchmark and fidelity guard, conditional generative verdict, optional mocked opt-in cloud; measure clean-vs-degraded metrics, performance preservation, payload isolation and costs. | Audio/data, app builder, evaluation | 6 |
| 5 | R-028, R-031: offline mockup-matched interactive UI, static report and measured costs/timings, Logic instructions and final install check on each platform. | Design/build, writing, evaluation | 5 |

Leave roughly $2 contingency from the $38 slice; per-assignment caps are smaller. Revisit ceilings after feasibility; no GPU spend without the required evidence and DECKARD path.

Reuse gate: research/code and licences first, including model weights as distinct from source code. Then record reuse/adapt/build decisions with reasons. Project is large enough to split after feasibility identifies stack and interfaces: candidate subprojects are licensed data/fixture tooling, analysis core, and DSP renderer/benchmarks, each with a self-contained contract, tests and separate budget. Keep the CLI/UI integration and release in the parent. Decide exact split and requirement ownership after research; no duplicate implementation.

Testing: generated 2–5 stems, 5–10 s, 16–22 kHz first; no bulk downloads. Freeze song-level holdouts and baseline metrics before tuning. Excerpt timing needs a realistic duration: four 10 s excerpts in a sufficiently long generated song, with matching workload/cache conditions and documented timing method. For full-render parity check DSP state at excerpt boundaries and avoid independent excerpt normalization. Do each full-scale confirmation once at its gate, including native platform smoke tests where required. Report what was actually measured and any infeasible cases.

Release gate: evaluate applicable requirement IDs independently against their exact done-when criteria. At most two fix/retest rounds before reporting a remaining failure. Assemble REVIEW.md once per phase (include listening files where applicable); batch any publication approval, and request a release only on a separate wake-up after verification of all applicable must-haves.

## Phase 5b — Real app (user rejection of v0.1.1, wake-up 175)

Context: v0.1.1 was rejected as CLI + bare report, not the mockup tool: no double-click Mac app, no menu, no play, no waveforms. Open: R-028 (v2), R-030 (v2), R-042, R-043, R-044, R-045, R-046. Verified base (R-009–R-027, R-029, R-031–R-041) is NOT reworked unless a Phase 5b test breaks it.

### Stage 5b-1 — Interactive interface + transport (R-028, R-042, R-043)
Owner files: `mixer/report.py`, `mixer/ui/` (new), `tests/test_ui_*`, `docs/ui-evidence/`, CLI `serve`/`report` wiring in `mixer/__main__.py` only as needed.
Deliverable: single offline HTML (or localhost-served) app matching `requirements/inputs/0dd127b5e6ef/mockup.html` at same viewport: menu (Open/Save/Export/Undo/Redo), Play/Pause/Stop, per-track waveform + playhead, level/pan/mute/solo, A/B toggle, meters, NL input if in mockup. Real Web Audio graph from `mixer/engine.py` render/chain semantics (no dead controls):
- Play advances AudioContext clock; meters move.
- Per-track waveform drawn; playhead moves.
- Solo on one track demonstrably silences others (measure the rendered signal, not just button state).
- Changing level while playing changes measured output within 0.1 dB of request; A/B within 0.5 LU.
- Open/save/reopen/export flow and undo/redo (menu + keyboard) produce identical state and files to CLI run.

### Stage 5b-2 — Mac app bundle + cross-platform releases (R-030, R-044)
Bundled Python runtime (PyInstaller or equivalent, LGPL) so the app does not rely on system python3. CI builds on macOS/Linux/Windows runners, smoke-launches, and produces `mixer-<version>-macos.zip` with checksums and Homebrew formula with real URLs/checksums. install_check.sh must pass on a clean folder.

### Stage 5b-3 — Real music, usability acceptance, release (R-045, R-046, then R-030/R-044 verify)
Real full-length licensed songs in the manifest, listening pack, stranger-usability evidence, final verification of R-030/R-044, then release v0.2.0.
