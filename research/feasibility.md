# Feasibility — multitrack AI mixer (phase 0, R-009)

Status: DOCUMENTATION ONLY. No media downloads, no builds, no tests run in this task.
No claims of measured performance. Complementary data survey: `research/landscape.md`
(written in parallel; this file does not depend on it existing yet) and
`research/data-licence-evidence.md` (fail-closed: unknown licence = rejected).
Titles for IDs not re-read verbatim this run are inferred from PLAN.md phase
groupings and marked ~; REQUIREMENTS.md remains authoritative.

## Measured facts vs hypotheses

Measured (repo facts): PLAN.md phase map and ceilings (total ~$38, ~$2 contingency);
spec v0.7 goal (stems + reference/preset/prompt + optional rough mix → per-track
chains, mix, master, Logic stock-plugin recipe; offline-first, macOS/Linux/Windows);
DECISIONS.md (no stack/source/model approved yet; unknown terms fail closed;
no media downloads until gates reviewed). Everything below labelled HYPOTHESIS
is an estimate to be tested at its phase gate, not a result.

## Verdict table — every active capability R-009–R-041

Verdict key: FEASIBLE = standard technique, build; CONDITIONAL = feasible only
if gate/fixture passes; RISKY = needs spike before commit. Cost = dev effort +
runtime resources (HYPOTHESIS, CPU unless stated).

| ID | Capability | Verdict | Est. cost / resources | Evidence / fixture that would suffice | Risk / limits |
|---|---|---|---|---|---|
| R-009 | Feasibility report | FEASIBLE (this file) | 0.5 d; $0 | This table + `library-candidates.md`, upstream URLs | Verdicts are hypotheses until phase gates measure them |
| R-010 | Data manifest + licence gate | FEASIBLE | 1–2 d; JSON+checksums, $0 | Refuse unknown-licence fixture; regenerated LICENSES/ATTRIBUTION match manifest | Upstream terms change; per-item record (not source-level) required |
| R-011 ~ | Gated acquisition | FEASIBLE | 1–2 d; disk for licensed items only | Manifest entry + licence URL per item; rejection log | Many sources 403/404/unverified in landscape survey — shortfall possible |
| R-012 ~ | Deterministic labelled fixture generation | FEASIBLE | 1 d; CPU synth, seed-fixed | 3 generated 8 s stems @16 kHz, identical re-run hash | Synthetic ≠ real sessions; holdout must stay frozen |
| R-013 ~ | Optional labelled separation | CONDITIONAL | 2–5 d; CPU ok small, GPU faster | Labelled stems → separation score on fixture | Demucs-class models heavy; licensing of weights separate; optional, not gating core |
| R-014 ~ | Mixed-format loading, errors name bad file | FEASIBLE | 0.5–1 d; libsndfile/soundfile | Corrupt-file fixture names file in error | Codec coverage varies per OS; test WAV/AIFF/FLAC at minimum |
| R-015 ~ | Instrument detection ≥85% labelled | CONDITIONAL | 2–4 d; labelled fixture needed | Accuracy on frozen labelled fixture, confusion report | 85% on synthetic may not transfer; class set must be small/fixed |
| R-016 ~ | Reproducible numeric descriptors | FEASIBLE | 1–2 d; numpy/scipy/librosa | Identical numbers on re-run; no reference audio retained | Descriptor choice drives targeting quality; keep small, documented set |
| R-017 ~ | Deterministic mix rendering | FEASIBLE | 3–5 d; CPU DSP | 3-stem 8 s fixture: no clip, beats unity baseline on tonal/masking metrics, byte-identical re-run | "Beats baseline" needs frozen metrics defined before tuning |
| R-018 ~ | Master -14 LUFS ±1, ≤-1 dBTP | FEASIBLE | 1 d; loudnorm/true-peak | Fixture master meets LUFS + true-peak; oversampling for TP | True-peak needs oversampling; platform float differences |
| R-019 ~ | Logic stock-plugin plan (mix-plan.json/md) | FEASIBLE | 2–3 d; schema + mapping table | Schema-valid plan; steps match rendered chain 1:1 | Logic stock names/params vary by version; mapping is manual, version-pinned |
| R-020 ~ | Targeting: reference/preset/prompt | CONDITIONAL | 3–5 d; descriptor-distance optimiser | Held-out fixture: distance to reference decreases; prompt moves descriptor stated direction | Prompt→descriptor is rule-based mapping, not free-form AI; "Wilco-like" prompts only partially mappable |
| R-021 ~ | Manual CLI (mixer set/run/report) | FEASIBLE | 1–2 d | `mixer set track +2dB` rendered within 0.1 dB | CLI surface must stay small; no GUI dependency |
| R-022 ~ | Offline bilingual (EN/ES) validated edits, ≥25 phrases | FEASIBLE | 2–3 d; rule parser, $0, no LLM needed | Known phrase applied+shown; unknown rejected, never guessed | Grammar coverage is finite; reject-by-default is the safe design |
| R-023 ~ | Exact undo / undo-all = baseline render | FEASIBLE | 0.5–1 d; edit log | Undo-all render byte-identical to baseline | Must store baseline params, not re-derive |
| R-024 ~ | Album profiles (numbers only) | FEASIBLE | 1–2 d; JSON profile | Song A edit → song B starts from profile; reset returns to zero | Profile must not store audio; offsets per instrument class only |
| R-025 ~ | Consistency report (loudness spread, tonal distance) | FEASIBLE | 0.5–1 d | 2-song fixture report numbers present | Only as good as descriptors (R-016) |
| R-026 ~ | Local UI (manual control) | FEASIBLE | 2–4 d; local web, no build step | Fader/pan/M/S update + save as overrides | Keep vanilla/local, offline, no CDN |
| R-027 ~ | A/B pack | FEASIBLE | 1 d | A/B files + labels generated from fixture | Listening quality not automatable; label clearly |
| R-028 ~ | Mockup-matched interactive UI, offline | FEASIBLE | 3–5 d | Elements vs mockup checklist; works with network off | Mockup fidelity vs effort; spectrum/meter must be real, not decorative |
| R-029 ~ | Persistent excerpt/approval workflow | FEASIBLE | 2–3 d; state file | Excerpt + approval persisted across restart | State schema must be versioned |
| R-030 ~ | Native build smoke (macOS arm64+Intel, Linux, Windows) | RISKY | 2–4 d + CI/machine access; packaging toolchain | Actual native build per platform, checksums, formula/install note | Highest platform risk; Python bundling (PyInstaller) vs native per-OS builds undecided until spike |
| R-031 ~ | Static report, Logic instructions, measured costs/timings, final install check | FEASIBLE | 1–2 d | Offline HTML opens; timings/costs table filled from real runs | Timings only credible if measured at gate, not estimated here |
| R-032 ~ | Restoration benchmark (clean vs degraded) | CONDITIONAL | 2–4 d; CPU for DSP restoration, GPU if ML | Degraded fixture + metric delta table | ML restoration needs licensed training data + weights licence; DSP baseline first |
| R-033 ~ | Fidelity guard (restoration must not harm clean input) | FEASIBLE | 1 d | Clean fixture metric unchanged after guard | Guard threshold is a tuning choice; freeze before testing |
| R-034 ~ | Conditional generative verdict | RISKY / likely DEFER | GPU + licensed data + weights; $ likely > phase ceiling | Only proceed if R-032 shows DSP insufficient AND licence+GPU path exists | Default verdict: out of scope unless evidence forces it; no GPU spend without gate |
| R-035 ~ | Optional mocked opt-in cloud | FEASIBLE as mock | 1–2 d; mock server, $0 | Mock payload isolation: no audio leaves by default; opt-in flag gates mock call | Real cloud = privacy + cost + licence review; mock proves interface only, not cloud quality |
| R-036 ~ | Excerpt speed (4×10 s excerpts, long generated song) | FEASIBLE | 1–2 d; cache reuse | Timed excerpt renders vs full render, documented method, matched cache conditions | Timing depends on cache/DSP state; method must be documented |
| R-037 ~ | Full-render parity at excerpt boundaries | CONDITIONAL | 1–2 d; DSP state continuity | Boundary samples/state match full render; no independent excerpt normalisation | Reverb/delay tails + lookahead break naive excerpting; needs state carry-over |
| R-038 ~ | Excerpt approval persists / re-render | FEASIBLE | incl. R-029 | Approved excerpt re-renders identically | Same state-versioning risk as R-029 |
| R-039 ~ | Rough-mix estimation (user's Logic rough mix as intent) | CONDITIONAL | 3–5 d; compare rough vs stems | Rough-mix fixture: delay/distortion intent detected as descriptor delta | Rough mix is a mix, not stems; recovering per-track intent is ill-posed — estimate direction only |
| R-040 ~ | Processed-track detection (tracks already carry effects) | CONDITIONAL | 2–4 d | Labelled processed/clean fixture, false-positive rate reported | High false-positive risk; conservative threshold, report rate not just accuracy |
| R-041 ~ | Respect policy (user intent / rough mix honoured, undoable) | FEASIBLE | 1 d; policy doc + edit log | Policy checklist test: intent preserved or explicitly overridden with undo | Policy is product decision; needs user wording, not just code |

## Cross-cutting constraints

- Native packaging (R-030): HYPOTHESIS — single Python package + PyInstaller-style
  bundle is cheapest, but per-OS signing/notarisation (macOS) and Windows code-signing
  are the real cost. Spike one platform before committing all three.
- Logic stock steps (R-019): plan must be a hand-maintained mapping from internal
  chain → Logic stock plugins (EQ, compressor, etc.), version-pinned; the renderer
  and the Logic recipe are parallel implementations of one plan, so drift = bug.
- Offline vs opt-in cloud/mock (R-035, R-020, R-022): default offline, audio never
  leaves machine, reference analysed to numbers only. Cloud only via explicit opt-in;
  phase 0–4 needs only a mock proving payload isolation. Any real cloud model needs
  separate privacy/licence review (DECKARD path per PLAN.md).
- Restoration/generative CPU/GPU (R-032–R-034): DSP restoration on CPU first;
  ML restoration/generation only conditionally, GPU + licensed data + weights
  licence required. Default: defer generative.
- Excerpt speed/parity (R-036–R-038): excerpts must carry DSP state across
  boundaries and share normalisation with full render, or parity fails.
- Rough mix + respect (R-039, R-041): rough mix treated as intent signal, never
  silently overridden; every automated change undoable (R-023).

## Planned smoke (not run)

3 generated 8 s stems at 16 kHz (deterministic seeds, labelled), one corrupt file,
one known + one unknown NL phrase, one reference, one rough mix. Full-size
confirmation only at each phase gate, once, per PLAN.md.

Upstream sources (for gate verification, not fetched this run): librosa
(https://github.com/librosa/librosa), python-soundfile
(https://github.com/bastibe/SoundFile.py), Spotify Pedalboard
(https://github.com/spotify/pedalboard), Demucs
(https://github.com/facebookresearch/demucs), Essentia
(https://github.com/MTG/essentia), pyloudnorm
(https://github.com/itsh powie/pyloudnorm → verify exact repo at gate).
Licences: see `library-candidates.md`; all unverified licences fail closed.
