# Review — multitrack-ai-mixer

Phase-5 status, with a summary of all verified requirements R-009..R-041
(except R-013). This is a documentation summary only; it does not change code.

## Status

- **32 verified, 1 not verified (R-013, should priority, in progress in
  REQUIREMENTS.md), 0 failed a test per REQUIREMENTS.md header.** The
  header line of `REQUIREMENTS.md` reads "32 of 33 verified · 0 done,
  waiting for a test · 1 in progress · 0 open · 0 failed a test", matching
  the counts below.
- **Budget spent: $8.01 of $38.00.**
- **Open item:** R-013 (should priority, phase 1 separation pipeline) is
  not verified. The independent evaluator strictly failed the real-song
  part (the synthetic pipeline passes 13/13), so R-013 is disclosed as
  not verified. It is non-blocking: **all 24 must-haves are verified, so
  release v0.1.0 (phase 5) is allowed with R-013 disclosed as a limitation**
  (see Honest limitations).
- **Verified must-haves (24):** R-009, R-010, R-011, R-012, R-014, R-015,
  R-016, R-017, R-018, R-019, R-021, R-022, R-023, R-024, R-026, R-027,
  R-030, R-032, R-034, R-036, R-037, R-038, R-039, R-041.
- **Verified shoulds (8):** R-020, R-025, R-028, R-029, R-031, R-033,
  R-035, R-040.

## Verified requirements, by phase

### Phase 0 — feasibility and data

- R-009 [must] Feasibility — a per-capability feasibility verdict is recorded.
- R-010 [must] Licence gate — only clearly licensed material is accepted.
- R-011 [must] Acquisition — licensed test/training material is acquired and recorded.

### Phase 1 — synthetic data, stem analysis (R-013 real-song part not done)

- R-012 [must] Synth generator — synthetic test material can be generated locally.
- R-014 [must] Stem loader — stems can be loaded for analysis.
- R-015 [must] Instrument detection — instruments in a session can be detected.
- R-016 [must] Descriptors — reproducible numeric descriptors are extracted.

### Phase 2 — core mixing

- R-017 [must] Per-track chains — a processing chain is built per track.
- R-018 [must] Mix balance — mix balance across tracks is computed and applied.
- R-019 [must] Master -14 LUFS — the master targets -14 LUFS.
- R-020 [should] Reference/prompt targeting — the mix can be steered toward a reference or prompt.

### Phase 3 — interaction

- R-021 [must] Manual controls — the mix can be fine-tuned by hand.
- R-022 [must] NL commands EN/ES offline — natural-language commands in English and Spanish work offline.
- R-023 [must] Edits with undo — edits can be made and undone.
- R-024 [must] Profiles — user profiles/preferences are stored.
- R-025 [should] Album report — an album-level report is produced.

### Phase 4 — Logic plan, rendering and delivery

- R-026 [must] Logic plan — a Logic stock-plugin plan is produced.
- R-027 [must] Deterministic render CLI 'mixer run' — rendering is deterministic.
- R-029 [should] A/B pack — an A/B comparison pack is produced.
- R-030 [must] Cross-platform builds — the package builds across platforms
  (verified local-only only; see limitations).
- R-032 [must] Restoration tier — a restoration tier is available.
- R-033 [should] Generative-tier verdict — a verdict on the generative tier is recorded.
- R-034 [must] Fidelity guard — a fidelity guard checks the output.
- R-035 [should] Optional cloud backend — a cloud backend is optional; the core path is offline.

### Phase 5 — report, cost and excerpt iteration

- R-028 [should] HTML report + interactive interface offline — the HTML report
  and interactive interface work offline.
- R-031 [should] Cost/speed report — cost and speed are measured and reported.
- R-036 [must] Excerpt selection — excerpts can be selected for focused work.
- R-037 [must] Excerpt iteration — iteration on an excerpt is supported.
- R-038 [must] Approve-and-apply — approved changes can be applied.
- R-039 [must] Rough-mix intent — rough-mix intent is captured.
- R-040 [should] Pre-processed-track detection — already-processed tracks can be detected.
- R-041 [must] Respect control — the respect control is honoured.

## Honest limitations

1. **R-013 separation pipeline — synthetic part works, real-song part not
   done (not verified — strict evaluator failed the real-song part, should priority, phase 1; non-blocking).** The synthetic
   separation pipeline works: 13/13 tests in `tests/test_separate.py` pass
   per independent evaluation, as documented in `docs/separation.md`
   (synthetic labelled mixtures, 2.0 s @ 16 kHz, mean +3.89 dB over the
   mixture baseline; absolute quality is weak and drums regress — see that
   document). The real-song part is NOT done because `data/manifest.json`
   is still empty (`"items": []`): no real licensed song has been admitted.
   Admission requires `evidence_reviewed=true`, which requires a human to
   open `evidence_url` and confirm the licence applies to that exact file —
   agents must not fake it. Way to close R-013: a human follows the
   checklist in `research/r013-candidates.md` for candidate 2, "Stay The
   Course" by Kevin MacLeod, CC-BY-4.0 (open `evidence_url`, confirm the
   licence and attribution, then download via `data/acquire.py`, compute
   the real sha256, set `evidence_reviewed=true`, add the item to
   `data/manifest.json`, and re-run `tools/manifest_gate.py`), and then
   separation is re-run on the real song. **No audio was downloaded** in
   the research behind this disclosure.
2. **R-030 cross-platform is verified as local-only.** There is no native
   macOS/Windows CI or release upload. A Homebrew formula is present, and
   the gaps are documented in `eval/phase5-verify.md`.
3. **Verification is at small generated scales, not full-size real songs.**
   For example, R-028 was verified at 5s @ 22050Hz; other checks used
   small synthetic sessions. Results on full-length real songs have not
   been confirmed here.

## How to run (from README)

Install the `mixer` wheel as described in `README.md`, put aligned stem
WAVs in `stems/` (or use generated synthetic test stems), then:

```sh
python -m mixer run --stems stems/ --out out/
python -m mixer report --plan out/mix-plan.json --out out/report.html
```

Open `out/report.html` for the per-run report. See `README.md` for the
full install and Logic-export steps.

## Repository note

This file is part of the repository.
