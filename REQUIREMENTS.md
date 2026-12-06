# Requirements

0 of 8 verified · 0 done, waiting for a test · 0 in progress · 8 open · 0 failed a test

Kept by Tyrell. The full history is in `requirements/changes.jsonl`; the inputs are in `requirements/inputs/`.

## [ ] R-001 Feasibility report and licensed data manifest
*open · must · version 1 · from mockup 0dd127b5e6ef*

Produce a feasibility verdict per capability with cost and data sufficiency, judging at least 10 sources. Every test/training item found on the internet is recorded in data/manifest.json with source, licence and URL, type, allowed use and checksum; unknown licences are refused and LICENSES.md/ATTRIBUTION.md are generated.

Done when:
- Open research/feasibility.md on a small sample and check a verdict, cost and data-sufficiency note per capability.
- Run the download tool on a fixture item with unknown licence and check it is refused.
- Check manifest entries for a short sample have licence URL, allowed use and checksum, and generated attribution files match.

## [ ] R-002 Stem analysis: loading, detection, descriptors
*open · must · version 1 · from mockup 0dd127b5e6ef*

Load stems in mixed formats and rates with errors naming the bad file, detect instruments at at least 85% on labelled sessions, and extract reproducible numeric descriptors (loudness, tone, dynamics, width) for stems and reference. Reference audio is analysed to numbers only and not kept.

Done when:
- Load 3 short stems (5-10s, 16-22kHz) and check descriptors are produced; corrupt one file and check the error names it.
- Run detection on a small labelled fixture and check accuracy is at least 85%.
- Re-run descriptor extraction and check identical numbers and no reference audio file is retained.

## [ ] R-003 Per-track chains, mix and master rendering
*open · must · version 1 · from mockup 0dd127b5e6ef*

Build a per-track chain with safe parameter ranges and no clipping, a mix beating the all-unity baseline on tonal balance and masking, and a master at -14 LUFS within +/-1 LU with true peak at or below -1 dBTP. Rendering mix.wav and master.wav via one-command CLI is deterministic.

Done when:
- Run mixer run on a 3-stem 8s fixture and check mix peak is below 0 dBFS and master loudness/true-peak meet -14 LUFS +/-1 and <=-1 dBTP.
- Compare the fixture mix against the unity baseline and check tonal/masking metrics improve.
- Re-run the same fixture and check mix.wav and master.wav are identical.

## [ ] R-004 Reference, preset and prompt targeting
*open · must · version 1 · from mockup 0dd127b5e6ef*

Accept a reference, a preset, or a prompt as target and move the mix descriptors in the stated direction, closer to the reference than the baseline on held-out small sessions. No audio leaves the machine.

Done when:
- Run on a small fixture with a reference and check descriptor distance to target decreases versus baseline.
- Run with a prompt such as 'more room on the drums' on a short fixture and check the room descriptor moves in that direction.
- Select a preset in the interface and check re-running changes the mix accordingly.

## [ ] R-005 Manual and natural-language fine-tuning with undo
*open · must · version 1 · from mockup 0dd127b5e6ef*

Allow per-track level, pan, mute and solo by hand in the interface and via mixer set, and at least 25 common English and Spanish phrases offline. Edits are validated, shown, and undoable; unknown phrases are rejected, never guessed, and undo-all restores the exact baseline render.

Done when:
- Set a track level by +2 dB via mixer set on a short fixture and check rendered level is within 0.1 dB of request.
- Run a known phrase fixture (e.g. 'vocal 2 dB louder') and check the edit is applied and shown; run an unknown phrase and check it is rejected.
- Undo all edits on the fixture and check the render matches the baseline render.

## [ ] R-006 Album profiles carry preferences across songs
*open · must · version 1 · from mockup 0dd127b5e6ef*

Store preferences per album as numbers: target, master settings, and offsets learned from user edits per instrument class. A new song starts from the profile, learned offsets can be shown and reset, and a consistency report compares loudness spread and tonal distance across songs.

Done when:
- Edit a track on song A fixture, save to profile, load song B fixture and check it starts from the profile settings.
- Show learned offsets per instrument class and reset them, checking they return to zero/default.
- Generate the consistency report for 2 short songs and check loudness spread and tonal distance are reported.

## [ ] R-007 Logic Pro plan and static report output
*open · should · version 1 · from mockup 0dd127b5e6ef*

Output schema-validated mix-plan.json and mix-plan.md with Logic Pro stock-plugin steps to recreate the mix, plus a static HTML report via mixer report. README explains exporting stems from Logic and applying the plan.

Done when:
- Run mixer report on a small fixture and validate mix-plan.json against mix-edit/mix-plan schema.
- Open mix-plan.md and check it lists per-track Logic stock-plugin steps matching the rendered chain.
- Open the static HTML report offline and check it shows mix/master results for the fixture.

## [ ] R-008 Cross-platform offline interface as in mockup
*open · must · version 1 · from mockup 0dd127b5e6ef*

Provide one self-contained program for macOS (Apple silicon and Intel), Linux and Windows with dependencies working on all three. The local web interface matches mockup 0dd127b5e6ef: steps, fine-tune bar, tracks table with detected instrument, chain, pan, level, meter and M/S, target, current vs target, profile, and master spectrum, and works offline.

Done when:
- Open the interface on a small fixture session and check elements match mockup 0dd127b5e6ef (steps, tracks table, target, profile, master spectrum).
- Drag a fader/pan and use M/S on a fixture track and check level/pan/mute/solo update and are saved as overrides.
- Run the interface with network disabled on the fixture and check it still loads and re-runs; note build smoke tests on 3 platforms are a scale check.

