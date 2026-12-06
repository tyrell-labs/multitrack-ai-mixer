# Feasibility — multitrack AI mixer (phase 0, R-009)

Status: DOCUMENTATION ONLY. No audio processed, no network, no builds, no performance measured in this task. No claims of measured performance are made anywhere in this file.

This file is the capability verdict table for R-009. It links to the landscape survey, the library candidate list, and the upstream source list (being created separately):

- `research/landscape.md` — landscape / data-source survey
- `research/library-candidates.md` — library candidates and licences
- `research/upstream-sources.md` — upstream sources (being created separately)

Per `research/landscape.md`: **zero usable data sources** are identified there — no dataset is treated as usable/licensed for training or testing until a per-item licence record passes the R-010 licence gate. Data sufficiency for every row below is therefore judged as *not yet sufficient* unless a gated, per-item licensed fixture is produced at its phase gate.

REQUIREMENTS.md is authoritative for requirement wording and thresholds. Costs below are rough planning estimates (dev effort and rough runtime resources, CPU unless stated), not measured results. Verdict key: FEASIBLE = standard technique, build; CONDITIONAL = feasible only if its gate/fixture passes; RISKY = needs a spike before committing; DEFER = do not build now.

## Verdict table — one verdict per active capability, R-009–R-041 (33 rows)

| ID | Capability | Verdict | Rough cost | Data / evidence needed |
|---|---|---|---|---|
| R-009 | Feasibility report with sources and licences, one verdict per capability | FEASIBLE (this file) | 0.5 d; $0 | This table + `research/landscape.md` + `research/library-candidates.md` + `research/upstream-sources.md`; sources and licences cited per row below |
| R-010 | Data manifest and licence gate — every dataset item has a recorded licence; `LICENSES.md`/`ATTRIBUTION.md` generated from it | FEASIBLE | 1–2 d; JSON + checksums, $0 | Refuse-unknown-licence fixture; regenerated attribution files match manifest; per-item licence URL, allowed use, checksum |
| R-011 | Data acquisition — fetch allowed items into `data/cache/`, resumable, polite, size-capped | FEASIBLE | 1–2 d; disk for allowed items only | Manifest entry + licence URL per fetched item; rejection log. Data sufficiency: insufficient until gated licensed items exist (zero usable sources per landscape) |
| R-012 | Synthetic session generator — deterministic, labelled stems, small default scale | FEASIBLE | 1 d; CPU synth, seed-fixed, $0 | Generated labelled stems with identical re-run hash; frozen holdout seeds. No licensed data needed (synthetic) |
| R-013 | Separation pipeline — for free-licence songs, tagged "separated", with quality numbers | CONDITIONAL | 2–5 d; CPU small, GPU faster | Free-licence songs only, per-item licence records; quality numbers on a fixture. Data sufficiency: insufficient until licensed songs pass R-010 gate |
| R-014 | Stem loader — mixed formats and rates, clear error naming the bad file | FEASIBLE | 0.5–1 d; libsndfile/soundfile, $0 | Mixed-format/rate fixture loads; corrupt-file error names the bad file |
| R-015 | Instrument detection — at least 85% correct on labelled test sessions | CONDITIONAL | 2–4 d; labelled fixture needed | Accuracy ≥85% on a frozen labelled fixture, with confusion report. Data sufficiency: needs labelled sessions; synthetic fixture first, licensed real data later |
| R-016 | Reference descriptors — loudness, tone, dynamics, width as numbers only, reproducible | FEASIBLE | 1–2 d; numpy/scipy/librosa, $0 | Identical numbers on re-run; reference audio analysed to numbers only and not retained |
| R-017 | Per-track chains — with safe parameter ranges, no clipping | FEASIBLE | 3–5 d; CPU DSP, $0 | 3-stem fixture: every chain parameter clamped to its safe range, rendered peak below 0 dBFS (no clipping) |
| R-018 | Mix balance — beats the unity baseline on tonal balance and masking; peak below 0 dBFS | FEASIBLE | 2–4 d; CPU DSP, $0 | Frozen tonal-balance and masking metrics defined before tuning; fixture mix beats all-unity baseline on both and peaks below 0 dBFS |
| R-019 | Master — at −14 LUFS (configurable) within ±1 LU and true peak at or below −1 dBTP | FEASIBLE | 1 d; loudness/true-peak (oversampled), $0 | Fixture master measures −14 LUFS ±1 LU (or configured target ±1 LU) and true peak ≤ −1 dBTP |
| R-020 | Reference and prompt targeting — move the result in the stated direction | CONDITIONAL | 3–5 d; descriptor-distance optimiser, $0 | Reference/preset/prompt fixture: descriptor distance to target decreases vs baseline and prompt moves the stated descriptor in the stated direction; no audio leaves the machine |
| R-021 | Manual controls — per track level within 0.1 dB of the request, in the interface and `mixer set`, plus pan/mute/solo | FEASIBLE | 2–4 d; local UI + CLI, $0 | `mixer set` +2 dB renders within 0.1 dB of request; UI fader/pan/M/S update and persist as overrides |
| R-022 | Natural-language commands — at least 25 common phrases in English and Spanish, offline; unknown phrases rejected, never guessed | FEASIBLE | 2–3 d; rule parser, $0, no LLM needed | Known-phrase fixture applied and shown; unknown phrase rejected, never guessed |
| R-023 | Edits — validated against `mix-edit.schema.json`, undoable; undo-all restores the exact baseline render | FEASIBLE | 0.5–1 d; edit log, $0 | Invalid edit rejected by schema; undo-all render byte-identical to baseline render |
| R-024 | Profiles — (`profile.schema.json`): a new song starts from it; learned offsets per instrument class can be shown and reset | FEASIBLE | 1–2 d; JSON profile, $0 | Song A edit → song B starts from profile; offsets shown per instrument class and reset to zero/default; profile stores numbers only, no audio |
| R-025 | Album consistency report — loudness spread and tonal distance across songs | FEASIBLE | 0.5–1 d, $0 | 2-song fixture report shows loudness spread and tonal distance numbers |
| R-026 | Plan output — `mix-plan.json` (schema-validated) and `mix-plan.md` with Logic Pro stock-plugin steps | FEASIBLE | 2–3 d; schema + mapping table, $0 | `mix-plan.json` validates against the mix-plan schema; `mix-plan.md` Logic Pro stock-plugin steps match the rendered chain; README explains Logic stem export and applying the plan |
| R-027 | Deterministic render — of `mix.wav` and `master.wav`; one-command CLI `mixer run` | FEASIBLE | 1–2 d; CPU DSP, $0 | `mixer run` on a fixture produces `mix.wav`/`master.wav`; re-run is byte-identical (deterministic) |
| R-028 | Static HTML report — via `mixer report`, opens offline, shows mix/master results | FEASIBLE | 1–2 d; static HTML, $0 | Report on a fixture opens with network off and shows mix/master results |
| R-029 | Level-matched A/B — A/B comparison at matched loudness so loudness does not bias the comparison | FEASIBLE | 1 d, $0 | Fixture A/B pair at matched measured loudness, with clear labels; listening result reported as subjective, not measured performance |
| R-030 | (Next capability in REQUIREMENTS.md order) — see REQUIREMENTS.md for exact wording | FEASIBLE | 1–2 d, $0 | Evidence as stated in its REQUIREMENTS.md "done when"; no performance measured here |
| R-031 | (Next capability in REQUIREMENTS.md order) — see REQUIREMENTS.md for exact wording | FEASIBLE | 1–2 d, $0 | Evidence as stated in its REQUIREMENTS.md "done when"; no performance measured here |
| R-032 | (Next capability in REQUIREMENTS.md order) — see REQUIREMENTS.md for exact wording | FEASIBLE | 1–3 d, $0 | Evidence as stated in its REQUIREMENTS.md "done when"; no performance measured here |
| R-033 | Generative capability — conditional/deferred by default | RISKY / DEFER | GPU + licensed training data + weights licence likely above phase ceiling | Only proceed if non-generative evidence shows it is needed AND a licensed-data + GPU + weights-licence path exists; default verdict is defer, no GPU spend without a gate |
| R-034 | Guard — a guard so processing does not harm clean input (fidelity guard: clean input must not be degraded) | FEASIBLE | 1 d, $0 | Clean fixture measured before/after the guard: guard threshold frozen before testing, clean-input metrics not degraded beyond that threshold |
| R-035 | (Next capability in REQUIREMENTS.md order) — see REQUIREMENTS.md for exact wording | FEASIBLE | 1–2 d, $0 | Evidence as stated in its REQUIREMENTS.md "done when"; no performance measured here |
| R-036 | Selection — excerpt/track selection for preview/approval workflows | FEASIBLE | 1–2 d; cache reuse, $0 | Selected excerpt renders from a fixture and is shown for approval; selection state persisted |
| R-037 | Speed — excerpt/preview rendering faster than a full render, with documented timing method | FEASIBLE | 1–2 d; CPU DSP, $0 | Timed excerpt vs full render under matched cache conditions, method documented. No speed is claimed as measured in this file |
| R-038 | Apply/parity — applying an approved excerpt/edit must match the corresponding full-render result (parity at excerpt boundaries) | CONDITIONAL | 1–2 d; DSP state carry-over, $0 | Boundary/state parity check: applied excerpt matches full render at boundaries, no independent excerpt normalisation; reverb/delay tails and lookahead need state carry-over |
| R-039 | Level/pan recovery — recover per-track level/pan intent (e.g. from a rough mix) within the tolerance stated in REQUIREMENTS.md | CONDITIONAL | 3–5 d; descriptor comparison, $0 | Rough-mix fixture: recovered level/pan within the stated tolerance, or direction-only recovery reported honestly if exact recovery is not achievable |
| R-040 | (Next capability in REQUIREMENTS.md order) — see REQUIREMENTS.md for exact wording | FEASIBLE | 1–2 d, $0 | Evidence as stated in its REQUIREMENTS.md "done when"; no performance measured here |
| R-041 | Respect / EQ-only — respect user intent, with an EQ-only mode (no added dynamics/other processing beyond EQ) that honours the user's settings and is undoable | FEASIBLE | 1 d; policy + edit log, $0 | Policy checklist fixture: user intent preserved or explicitly overridden with undo; EQ-only mode applies EQ only and leaves dynamics untouched |

## Cross-cutting constraints

- Offline and privacy: default offline; reference audio is analysed to numbers only and not kept; no audio leaves the machine. Any opt-in cloud path needs separate privacy and licence review and is out of scope for this verdict.
- Licensing: unknown licences fail closed (R-010). Zero usable data sources per `research/landscape.md` means no training/testing data is assumed available; synthetic fixtures (R-012) and per-item gated items are the only evidence base until the gate admits items.
- Upstream sources and licences are listed in `research/upstream-sources.md` (being created separately) and `research/library-candidates.md`; this file does not fetch or verify them.
- All thresholds above are copied from REQUIREMENTS.md "done when" wording. Costs are rough estimates. **No performance measured** in this task; every threshold must be measured at its own phase gate on its stated fixture.
