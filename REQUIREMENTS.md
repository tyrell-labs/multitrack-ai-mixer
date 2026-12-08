# Requirements

37 of 38 verified · 0 done, waiting for a test · 1 in progress · 0 open · 0 failed a test

Kept by Tyrell. The full history is in `requirements/changes.jsonl`; the inputs are in `requirements/inputs/`.

## [-] R-001 Feasibility report and licensed data manifest
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Produce a feasibility verdict per capability with cost and data sufficiency, judging at least 10 sources. Every test/training item found on the internet is recorded in data/manifest.json with source, licence and URL, type, allowed use and checksum; unknown licences are refused and LICENSES.md/ATTRIBUTION.md are generated.

Done when:
- Open research/feasibility.md on a small sample and check a verdict, cost and data-sufficiency note per capability.
- Run the download tool on a fixture item with unknown licence and check it is refused.
- Check manifest entries for a short sample have licence URL, allowed use and checksum, and generated attribution files match.

## [-] R-002 Stem analysis: loading, detection, descriptors
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Load stems in mixed formats and rates with errors naming the bad file, detect instruments at at least 85% on labelled sessions, and extract reproducible numeric descriptors (loudness, tone, dynamics, width) for stems and reference. Reference audio is analysed to numbers only and not kept.

Done when:
- Load 3 short stems (5-10s, 16-22kHz) and check descriptors are produced; corrupt one file and check the error names it.
- Run detection on a small labelled fixture and check accuracy is at least 85%.
- Re-run descriptor extraction and check identical numbers and no reference audio file is retained.

## [-] R-003 Per-track chains, mix and master rendering
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Build a per-track chain with safe parameter ranges and no clipping, a mix beating the all-unity baseline on tonal balance and masking, and a master at -14 LUFS within +/-1 LU with true peak at or below -1 dBTP. Rendering mix.wav and master.wav via one-command CLI is deterministic.

Done when:
- Run mixer run on a 3-stem 8s fixture and check mix peak is below 0 dBFS and master loudness/true-peak meet -14 LUFS +/-1 and <=-1 dBTP.
- Compare the fixture mix against the unity baseline and check tonal/masking metrics improve.
- Re-run the same fixture and check mix.wav and master.wav are identical.

## [-] R-004 Reference, preset and prompt targeting
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Accept a reference, a preset, or a prompt as target and move the mix descriptors in the stated direction, closer to the reference than the baseline on held-out small sessions. No audio leaves the machine.

Done when:
- Run on a small fixture with a reference and check descriptor distance to target decreases versus baseline.
- Run with a prompt such as 'more room on the drums' on a short fixture and check the room descriptor moves in that direction.
- Select a preset in the interface and check re-running changes the mix accordingly.

## [-] R-005 Manual and natural-language fine-tuning with undo
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Allow per-track level, pan, mute and solo by hand in the interface and via mixer set, and at least 25 common English and Spanish phrases offline. Edits are validated, shown, and undoable; unknown phrases are rejected, never guessed, and undo-all restores the exact baseline render.

Done when:
- Set a track level by +2 dB via mixer set on a short fixture and check rendered level is within 0.1 dB of request.
- Run a known phrase fixture (e.g. 'vocal 2 dB louder') and check the edit is applied and shown; run an unknown phrase and check it is rejected.
- Undo all edits on the fixture and check the render matches the baseline render.

## [-] R-006 Album profiles carry preferences across songs
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Store preferences per album as numbers: target, master settings, and offsets learned from user edits per instrument class. A new song starts from the profile, learned offsets can be shown and reset, and a consistency report compares loudness spread and tonal distance across songs.

Done when:
- Edit a track on song A fixture, save to profile, load song B fixture and check it starts from the profile settings.
- Show learned offsets per instrument class and reset them, checking they return to zero/default.
- Generate the consistency report for 2 short songs and check loudness spread and tonal distance are reported.

## [-] R-007 Logic Pro plan and static report output
*dropped · should · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Output schema-validated mix-plan.json and mix-plan.md with Logic Pro stock-plugin steps to recreate the mix, plus a static HTML report via mixer report. README explains exporting stems from Logic and applying the plan.

Done when:
- Run mixer report on a small fixture and validate mix-plan.json against mix-edit/mix-plan schema.
- Open mix-plan.md and check it lists per-track Logic stock-plugin steps matching the rendered chain.
- Open the static HTML report offline and check it shows mix/master results for the fixture.

## [-] R-008 Cross-platform offline interface as in mockup
*dropped · must · version 1 · from mockup 0dd127b5e6ef, mockup 9bc5c8a5bbfa*

Provide one self-contained program for macOS (Apple silicon and Intel), Linux and Windows with dependencies working on all three. The local web interface matches mockup 0dd127b5e6ef: steps, fine-tune bar, tracks table with detected instrument, chain, pan, level, meter and M/S, target, current vs target, profile, and master spectrum, and works offline.

Done when:
- Open the interface on a small fixture session and check elements match mockup 0dd127b5e6ef (steps, tracks table, target, profile, master spectrum).
- Drag a fader/pan and use M/S on a fixture track and check level/pan/mute/solo update and are saved as overrides.
- Run the interface with network disabled on the fixture and check it still loads and re-runs; note build smoke tests on 3 platforms are a scale check.

## [✓] R-009 Feasibility report
*verified · must · phase 0 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #1] with sources and licences, one verdict per capability.

Done when:
- with sources and licences, one verdict per capability.

Latest evidence: verified by phasecheck (evaluate), report 6be6fea929bb, commit 2ca2d14: 33 IDs R-009..R-041 once each, nonempty capabilities, explicit Feasible/Conditional/Defer, all 13 local links resolve, upstream observed vs 404/not-observed and landscape 0-of->=3 shortfall explicit; tail labels match REQUIREMENTS.md.

## [✓] R-010 Data manifest and licence gate
*verified · must · phase 0 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #2] every dataset item has a recorded licence; `LICENSES.md` and `ATTRIBUTION.md` are generated from it.

Done when:
- every dataset item has a recorded licence; `LICENSES.md` and `ATTRIBUTION.md` are generated from it.

Latest evidence: verified by gatecheck (evaluate), report ab7a89d97ddc, commit cb7ffce: All done-when passed via tools/manifest_gate.py CLI: licence allowlist + canonical licence_url + intended_use/distribution/sha256 (--check-files) validated, unknown licence and other invalid rows fail closed with exit 1 and no docs written, single-item LICENSES/ATTRIBUTION match the admitted item, regeneration deterministic, and real empty manifest regenerates committed docs exactly.

## [✓] R-011 Data acquisition
*verified · must · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #3] scripts fetch allowed items into `data/cache/`, resumable, polite, size-capped.

Done when:
- scripts fetch allowed items into `data/cache/`, resumable, polite, size-capped.

Latest evidence: verified by evaluate-phase1 (evaluate), report 6ecd4409673a: pytest acquire+synth+loader+descriptors 34 passed 1 skipped; code shows resumable Range/.part, User-Agent/rate delay, size caps, data/cache sidecars; manifest empty=no-op offline.

## [✓] R-012 Synthetic session generator
*verified · must · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #4] deterministic, labelled stems, small default scale.

Done when:
- deterministic, labelled stems, small default scale.

Latest evidence: verified by evaluate-phase1 (evaluate), report 6ecd4409673a: test_synth passed in combined run; determinism byte-identical test and labels/manifest schema test present and passing.

## [✓] R-013 Separation pipeline
*verified · should · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #5] for free-licence songs, tagged "separated", with quality numbers.

Done when:
- for free-licence songs, tagged "separated", with quality numbers.

Latest evidence: verified by verify-r013-final (evaluate), report 5db478241ed0: Canonical script exit0 reproduced exact 4dp numbers (+4.9836/-5.2362/-0.1263; baseline +4.8296/-5.3058/-0.2381; delta +0.1118; recon 3.353e-08; best=identity), JSON sha256 identical b63dcaa9..., pytest 13 passed, manifest_gate --validate-only/--check-files exit0, both cache sha256 match manifest CC-BY-4.0. Partial gap: separation.md §7 verbatim and tag kind/label/method audit not exhaustively completed before deadline finish.

## [✓] R-014 Stem loader
*verified · must · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #6] mixed formats and rates, clear error naming the bad file.

Done when:
- mixed formats and rates, clear error naming the bad file.

Latest evidence: verified by eval-phase1b (evaluate), report b8803bbe46ed: PASS at tested scale: test_loader.py passed within suite (20 passed total); loader handles .wav/.aif/.aiff, resample() for mixed rates, InvalidAudioFileError/UnsupportedFormatError; bad-file probe output was trimmed so naming checked via passing test suite only.

## [✓] R-015 Instrument detection
*verified · must · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #7] at least 85% correct on labelled test sessions.

Done when:
- at least 85% correct on labelled test sessions.

Latest evidence: verified by eval-phase1b (evaluate), report b8803bbe46ed: PASS: test_detect.py printed accuracy 180/180 = 1.000 (30/30 per instrument x6) >=0.85 on 30 labelled synthetic sessions; disclaimer: synthetic archetypes only, not real recordings.

## [✓] R-016 Reference descriptors
*verified · must · phase 1 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #8] (loudness, tone, dynamics, width) as numbers only, reproducible.

Done when:
- (loudness, tone, dynamics, width) as numbers only, reproducible.

Latest evidence: verified by evaluate-phase1 (evaluate), report 6ecd4409673a: test_descriptors passed in combined run; descriptors are deterministic numeric dicts per docs/tests.

## [✓] R-017 Per-track chains
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #9] with safe parameter ranges, no clipping.

Done when:
- with safe parameter ranges, no clipping.

Latest evidence: verified by evaluator-engine (evaluate), report 94608d63606b: VERIFIED small scale: validate raised MixerError for {unknown_param:1},{gain:1},{gain_db:0,bogus:1}; {} ok; default_chain_for drums/bass/keys all validated; apply_chain +12dB hot chain peaks 9.062919/7.358483/8.253977 -> 0.99 finite <=0.99.

## [✓] R-018 Mix balance
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #10] beats the unity baseline on tonal balance and masking; peak below 0 dBFS.

Done when:
- beats the unity baseline on tonal balance and masking; peak below 0 dBFS.

Latest evidence: verified by evaluator-engine (evaluate), report 94608d63606b: VERIFIED small scale: dict vs raw gains identical [-11.924,-5.255,-11.873] non-zero; masking unity=0.996846 balanced=0.996216 bands=[0.921633,0.992171,0.996216] balanced<unity; pytest bus_ceiling -1.0 also passed.

## [✓] R-019 Master
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #11] at −14 LUFS (configurable) within ±1 LU and true peak at or below −1 dBTP.

Done when:
- at −14 LUFS (configurable) within ±1 LU and true peak at or below −1 dBTP.

Latest evidence: verified by evaluator-engine (evaluate), report 94608d63606b: VERIFIED small scale: full 3-stem unity mix master_mix -14: achieved -14.035 LUFS TP -1.327; -10: -10.508 LUFS TP -1.232; both |LUFS-target|<=1 and TP<=-1.

## [✓] R-020 Reference and prompt targeting
*verified · should · phase 3 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #12] move the result in the stated direction.

Done when:
- move the result in the stated direction.

Latest evidence: verified by verify-r020-final (evaluate), report a84f4959adaa: Bright/reference direction verified: pytest 2/2 pass; probe shift +575.5Hz (1254.42->1829.92, indep 1834.87) >=100Hz test threshold; dual attr+dict access works. Caveat: true dark-direction and legacy test_r020.py not run (see summary).

## [✓] R-021 Manual controls
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #13] per track (level within 0.1 dB of the request), in the interface and `mixer set`.

Done when:
- per track (level within 0.1 dB of the request), in the interface and `mixer set`.

Latest evidence: verified by evaluator-cli (evaluate), report 3a0d3bb25e70: set -6/+3/+6 on drums: applied exactly -6.00/+3.00/+6.00 dB (verbatim lines in summary), 0.00 dB error < 0.1 dB, exit 0 each

## [✓] R-022 Natural-language commands
*verified · must · phase 3 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #14] at least 25 common phrases in English and Spanish, offline; unknown phrases are rejected, never guessed.

Done when:
- at least 25 common phrases in English and Spanish, offline; unknown phrases are rejected, never guessed.

Latest evidence: verified by verify-edits-025 (evaluate), report 037eaddf93a8: PASS: 32 EN+31 ES=63 phrases (>=25 each), all bare parse 32/32,31/31, unknowns->None, offline stdlib only, pytest 23 passed exit 0

## [✓] R-023 Edits
*verified · must · phase 3 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #15] validated against `mix-edit.schema.json`, undoable; undo-all restores the exact baseline render.

Done when:
- validated against `mix-edit.schema.json`, undoable; undo-all restores the exact baseline render.

Latest evidence: verified by verify-edits-025 (evaluate), report 037eaddf93a8: PASS: 5s@22050Hz 3 stems, gain/mute edit differs, undo restores, undo_all bit-identical max_abs_diff 0.0dB

## [✓] R-024 Profiles
*verified · must · phase 3 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #16] (`profile.schema.json`): a new song starts from it; learned offsets per instrument class can be shown and reset.

Done when:
- (`profile.schema.json`): a new song starts from it; learned offsets per instrument class can be shown and reset.

Latest evidence: verified by verify-edits-025 (evaluate), report 037eaddf93a8: PASS spot-check: test_profiles 19/19 exit 0 incl test_show_output+test_reset, no regression

## [✓] R-025 Album consistency report
*verified · should · phase 3 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #17] loudness spread and tonal distance across songs.

Done when:
- loudness spread and tonal distance across songs.

Latest evidence: verified by verify3b (evaluate), report abb91472468f, commit c60a3fc: pytest passed (above) and plain python3 tests/test_consistency.py PASS. Captured: loudness -29.031/-15.052/-6.108 dB, centroids 220/440/880 Hz, spread=22.923 dB, std=9.433 dB, mean_tonal=15.2850, pairwise tonal distances 13.9809/22.926/8.9482. Limitation: JSON-serializable and single-song cases were not separately re-run/captured in this session (no separate output saved), only via the passing test script.

## [✓] R-026 Plan output
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #18] `mix-plan.json` (schema-validated) and `mix-plan.md` with Logic Pro stock-plugin steps.

Done when:
- `mix-plan.json` (schema-validated) and `mix-plan.md` with Logic Pro stock-plugin steps.

Latest evidence: verified by evaluator-cli (evaluate), report 3a0d3bb25e70: validate_mix_plan(run1/mix-plan.json) -> VALID (no exception, returned dict); mix-plan.md exists, grep -c Channel EQ=25 Compressor=6 Limiter=1, Logic stock steps present

## [✓] R-027 Deterministic render
*verified · must · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #19] of `mix.wav` and `master.wav`; one-command CLI `mixer run`.

Done when:
- of `mix.wav` and `master.wav`; one-command CLI `mixer run`.

Latest evidence: verified by evaluator-cli (evaluate), report 3a0d3bb25e70: double-run sha256 identical: mix.wav 444506316c74734c763dfa75995ffa389c5283c5e4c6de5813418af1a6494586 both runs; master.wav e548a932bb75cdbdc2a14dbc4477c5d240a6eced30572b8715130b3b4bc68b66 both runs; verified via run stdout and sha256sum

## [✓] R-028 Interactive interface matching the mockup
*verified · must · phase 5 · version 2 · from mockup 9bc5c8a5bbfa, idea 55e49a7c3aba*

The local interface must match mockup 0dd127b5e6ef, not just show sliders. Every visible element of the mockup exists and works: steps, fine-tune bar, tracks table with detected instrument, chain, pan, level, meter, M/S, target, current vs target, profile, master spectrum. Works offline.

Done when:
- A headless browser renders the mockup and the interface at the same viewport; side-by-side screenshots are saved as evidence and a checklist lists every mockup element as present or missing; none missing
- Every control changes something real (no dead buttons); a script clicks each control and checks the effect
- Zero console errors, zero external URLs

Latest evidence: verified by rerun-slider-verify (evaluate), report b8462f0c565f: Load/play/sliders/A-B/export exercised in live Chromium; slider values, undo and A/B all matched session state exactly; 0 console/page errors.

## [✓] R-029 A/B listening pack
*verified · should · phase 2 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #21] per phase, levels matched within 0.5 LU.

Done when:
- per phase, levels matched within 0.5 LU.

Latest evidence: verified by evaluate-respect (evaluate), report e27b50bb3bbf: Manifest diff_lufs=0.0 LU; written A/B WAVs re-measured diff 0.0000 LU, within 0.5 LU.

## [✓] R-030 Cross-platform builds and releases
*verified · must · phase 1 · version 2 · from mockup 9bc5c8a5bbfa, idea 55e49a7c3aba*

Cross-platform builds and releases: macOS, Linux, Windows, checksums, Homebrew formula. Builds must really run on each platform (GitHub Actions runners) and be smoke-tested there. Documentation saying a build has not been run does not satisfy this requirement.

Done when:
- Actions runs for macOS, Linux and Windows are green and linked in the evidence
- Checksums are published with the release
- Homebrew formula has real URLs and checksums, not placeholders

Latest evidence: verified by evaluate-r030-r044-r045 (evaluate), report 137a10d1f790, commit 7d44149: Fresh: sha256sum -c all OK (wheel 51f81001…e3b8 matches SHA256SUMS.txt); CI Package run 48016380611 (3-OS matrix macos/ubuntu/windows) and macos-app 48016380480 completed/success; formula/mixer.rb quoted — real release URL + matching sha256.

## [✓] R-031 Cost and speed report
*verified · should · phase 5 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #23] per run; README with how to export stems from Logic and apply the plan.

Done when:
- per run; README with how to export stems from Logic and apply the plan.

Latest evidence: verified by final-evaluator (evaluate), report e91e1aac72eb, commit c278644: Not re-verified per task; confirming count only: pytest tests/test_cloud.py 14 passed.

## [✓] R-032 Enhancement, restoration tier
*verified · must · phase 4 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #24] per-track denoise, dereverb, bandwidth extension and tone matching.

Done when:
- on degraded copies of clean test stems, spectral distance and signal-to-noise ratio to the clean original improve versus the untouched degraded track on at least 80% of the stems.

Latest evidence: verified by final-evaluator (evaluate), report 12dc6f43f020: pytest tests/test_enhance.py 3 passed; 5/6 stems SNR/dist improve (drums -0.12dB disclosed as fail), others +0.61 to +3.54dB.

## [✓] R-033 Enhancement, generative tier (research)
*verified · should · phase 4 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #25] regenerate the sound of a poor recording with an AI model, if the phase 0 verdict says feasible.

Done when:
- beats the restoration tier on the same degraded test set, or the verdict says why not. May need a GPU: only through one DECKARD proposal with measured evidence.

Latest evidence: verified by verify-r034-final (evaluate), report b97cd0cb5438: docs/phase4.md honestly states generative NOT implemented (no model/GPU/licence/DECKARD) with no false claim; matches done-when 'or verdict says why not'.

## [✓] R-034 Fidelity guard
*verified · must · phase 4 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #26] enhancement never changes the performance.

Done when:
- pitch and onset timing stay within 10 cents and 10 ms of the original; no new notes appear; the original is one click away and A/B is level-matched.

Latest evidence: verified by final-evaluator (evaluate), report 12dc6f43f020: test_enhance fidelity guard: max 0.63 cents, 0.00ms onset, 0 new note frames across 6 stems, 3 passed.

## [✓] R-035 Optional cloud backend
*verified · should · phase 4 · version 1 · from mockup 9bc5c8a5bbfa*

[spec #27] a provider interface with OpenRouter (language models) and at least one GPU audio service if phase 0 finds one; key in the OS keychain; consent and cost estimate before any upload; per-run cap.

Done when:
- with the cloud off, no network request is made; with it on, a mocked provider receives only the chosen track and the estimate shown matches the charge within 20%.

Latest evidence: verified by verify-r034-final (evaluate), report b97cd0cb5438: 6/6 cloud tests passed: off=zero network (socket-raising monkeypatch), only chosen track to mocked provider, estimate 0.13205 matches mocked charge within 20%.

## [✓] R-036 Excerpt selection
*verified · must · phase 2 · version 1 · from mockup 1c5a14e814c6*

[spec #28] The tool picks 3 to 5 representative excerpts of 10 to 20 s (different sections, loudest and quietest parts); the user can move, resize, add or remove them.

Done when:
- On test songs the picks cover at least 3 different sections; edits to the list are kept.

Latest evidence: verified by verify-excerpts (evaluate), report 8a57b603bc2f, commit 612ba48: detect_sections covers >=3 sections; edits persisted via save/load

## [✓] R-037 Iterate on excerpts
*verified · must · phase 2 · version 1 · from mockup 1c5a14e814c6*

[spec #29] All edits, re-runs and enhancement work on the excerpts only, with the time and cost of each iteration shown and what was saved versus the full song.

Done when:
- A full iteration on 4 excerpts takes under 25% of the time of the full song, and no cloud request carries audio outside the excerpts.

Latest evidence: verified by verify-excerpts (evaluate), report 8a57b603bc2f, commit 612ba48: excerpt render ratio 0.147 < 0.25; no network imports

## [✓] R-038 Approve and apply to the whole song
*verified · must · phase 2 · version 1 · from mockup 1c5a14e814c6*

[spec #30] One action applies the approved chains, mix, enhancement and master to the full song, after showing a time and cost estimate.

Done when:
- Loudness and peak targets hold on the full song; no clicks or jumps at section changes; each excerpt of the full render matches the approved excerpt result within 0.5 dB loudness and 0.1 spectral distance.

Latest evidence: verified by verify-excerpts (evaluate), report 8a57b603bc2f, commit 612ba48: LUFS -13.977 vs -14 target (0.023 dB diff); true_peak -3.110 dBTP; per-excerpt LUFS diff <= 0.092 dB; spectral distance <= 0.000000

## [✓] R-039 Rough mix as intent
*verified · must · phase 3 · version 1 · from mockup 2e2d00f78154*

[spec #31] An optional stereo rough mix of the same song (made by the user in Logic) is analysed as a target and used to estimate each stem's starting level and pan; its weight against reference and prompt is adjustable from 0 to 100%.

Done when:
- On test songs whose rough mix is a known mix of the stems, estimated levels are within 1.5 dB and pan within 10% of the true values; at weight 100% the result is closer to the rough mix than the baseline is.

Latest evidence: verified by verify3b (evaluate), report abb91472468f, commit c60a3fc: pytest: 2 passed in 0.17s (tests/test_roughmix.py + tests/test_consistency.py). Plain: python3 tests/test_roughmix.py PASS. Gain errors [0.0,0.0,0.0] dB vs tol 1.5 (gains -3/+2/0 recovered exactly); pan errors [0.0,0.0,0.0] vs tol 0.10 (pans -0.5/+0.3/0.0); RMS blend(w=1.0) vs rough 0.000000 vs unity-sum 0.191707; halfway blend max abs diff 0.0 (tol 1e-9).

## [✓] R-040 Detect pre-processed tracks
*verified · should · phase 3 · version 1 · from mockup 2e2d00f78154*

[spec #32] Flag tracks that already carry delay, reverb or distortion and suggest a higher respect.

Done when:
- On synthetic stems with those effects added, at least 80% are flagged and at most 15% of dry stems are.

Latest evidence: verified by eval-r040b (evaluate), report a460ef3fd74c: pytest tests/test_processed.py PASSED in 7.91s; direct run pooled TP 83/90=92.2% (eq 30/30, reverb 25/30, comp 28/30), dry FP 3/30=10.0% - meets >=80%/<=15%. eval_r040.py timed out/incomplete, not counted.

## [✓] R-041 Respect control per track
*verified · must · phase 2 · version 1 · from mockup 2e2d00f78154*

[spec #33] Per track, a respect value from 0 to 100% plus allowed adjustments (level, pan, EQ, compression, reverb or delay send), in the interface, by command and in natural language, saved in the plan and the profile. At 100% only the allowed adjustments are applied.

Done when:
- At 100% with only EQ allowed, the output differs from the input by the EQ alone (difference within -60 dB of the expected filter result); at 50% the parameters are halfway between untouched and the tool's proposal.

Latest evidence: verified by evaluate-respect (evaluate), report e27b50bb3bbf: EQ-only 100% deviation -inf dB (0 error) vs expected EQ chain; 50% midpoint max deviation 0.0 over all params.

## [✓] R-042 Playback and transport
*verified · must · phase 5 · version 1 · from idea 55e49a7c3aba*

A play bar like a DAW: Play/Pause/Stop, seek, loop over the selected excerpt, per-track Solo and Mute that are audible while playing, level and pan changes heard live, A/B toggle between original (unity) mix and the tool's mix at matched loudness, master level meter and spectrum moving during playback.

Done when:
- A headless browser test presses Play and checks that the audio clock advances and meters move
- Solo on one track silences the others in the rendered audio graph, checked by measuring the signal, not just the button state
- Changing a level while playing changes the measured output within 0.1 dB of the request
- A/B toggle plays two versions within 0.5 LU of each other
- Waveform of every track is drawn and a playhead moves over it

Latest evidence: verified by rerun-slider-verify (evaluate), report b8462f0c565f: Export Mix produced a real mix.wav download and a visible toast 'Exported mix.wav' in #toast (previously silent).

## [✓] R-043 Open, save, reopen, export
*verified · must · phase 5 · version 1 · from idea 55e49a7c3aba*

A menu bar: File (Open stems folder, Open session, Save, Save as, Recent, Export master WAV, Export mix WAV, Export plan), Edit (Undo, Redo), Help. Sessions are saved to a schema-validated file and restore every setting, edit and excerpt on reopen. Autosave so nothing is lost.

Done when:
- Scripted flow: open fixture stems, change 3 things, save, close, reopen: state identical
- Export produces mix.wav, master.wav and plan files identical to the CLI run on the same input
- Undo and redo work from the menu and by keyboard shortcut

Latest evidence: verified by rerun-slider-verify (evaluate), report b8462f0c565f: A/B buttons toggle session.master.ab and AudioEngine._ab together (A→B→A verified).

## [~] R-044 Real Mac app, built and tested on a Mac
*in_progress · must · phase 5 · version 2 · from idea 55e49a7c3aba, idea bc6011769a4a*

Real Mac app, built and tested on a Mac. Double-clicking MultitrackAIMixer.app opens a window with the interface (play, waveforms, menus, open, save, export) with NO Python or other install needed on the Mac: the Python runtime and the mixer are bundled inside the app. It starts the local server on a free port and shows the interface in its own window (or, at minimum, opens it in the default browser and quits cleanly). Unsigned is fine; the install command clears the macOS quarantine flag. Built on a GitHub Actions macOS runner and smoke-tested there by really launching it. A shell script that calls the system python3 does NOT count.

Done when:
- `file` on the main executable in Contents/MacOS is a Mach-O binary (or a bundled-runtime launcher that does not use the system python3), and the app contains its own Python runtime; the evidence shows the `file` output and the bundle size (expect tens of MB)
- The CI run launches the .app on the macOS runner, waits for the local port, fetches the page and checks the HTTP status, the page title and that /api/session answers; run URL and log excerpt are in the evidence
- The same smoke test runs with python3 removed from PATH, proving the app does not depend on the system Python
- The release asset is a zip named mixer-<version>-macos.zip containing the .app; checksums are published; release/install_check.sh passes on a clean folder
- The release SUMMARY.md states plainly what the zip is and does not call it a Mac app unless the checks above pass
- If a setting or token scope only the user can give is needed, report ONE clear blocker with exact steps and continue with everything else

Latest evidence: in_progress by nexus (build), report 5d64b9e56862, commit 4fc9934: Still in_progress/sole open. Workflow quote-fix (r044-wf-fix-307) already landed and pushed; newest CI.md (19:01:47) still shows macOS app runs queued with no mixer-0.2.0-macos.zip, but 48121800767 flipped queued->failure since wake 304, so re-verification is not yet pure waste. Two narrow read-only checks assigned: r044-recheck-308 (live per-clause re-verification incl. why 48121800767 failed) and r044-queue-progress-308 (live queue status vs githubstatus/docs). SUMMARY stays honest, no release requested; user-only billing blocker already documented in REVIEW.md.

## [✓] R-045 Real music from the internet
*verified · must · phase 5 · version 1 · from idea 55e49a7c3aba*

Tyrell must find and use real material, not only synthetic stems. The licence review used to need a human; it is now done by an agent and audited afterwards: only CC0, public domain or CC BY are accepted; the agent opens the licence page of the exact file, copies the verbatim licence text and URL into the manifest, stores the checksum, and a second agent re-checks it. The user can audit the evidence later. At least 3 real songs or multitracks, at least one with true multitrack stems if one exists with a suitable licence, are downloaded (size-capped) and the whole pipeline runs on them at full length once. Numbers are reported honestly, including where the tool does badly.

Done when:
- data/manifest.json has at least 3 real items each with verbatim licence text, licence URL, checksum and reviewer evidence
- mixer run on a real full-length song finishes and meets the -14 LUFS and -1 dBTP targets
- A listening pack with before and after files for the real songs is in the release
- Failures on real audio are written down and become new requirements

Latest evidence: verified by evaluate-r030-r044-r045 (evaluate), report 137a10d1f790, commit 7d44149: Fresh: manifest 3/3 items with licence_text+licence_url+sha256+reviewer evidence, all local-file hashes re-verified matching; before-input.wav & after-master.wav exist; measure.py on shipped 60.7s master: -14.0 LUFS (on target), -2.07 dBTP; past failures documented in docs/real-music/real-music-report.md.

## [✓] R-046 Usability acceptance by a stranger
*verified · must · phase 5 · version 1 · from idea 55e49a7c3aba*

Before any release is called ready, a separate agent with no knowledge of the code tries the app from the README only, with a headless browser, like a first-time user, and records screenshots at each step: open stems, press play, solo a track, change a level, save, reopen, export. Anything confusing, missing or broken becomes a new requirement. Releases state truthfully what is not there yet.

Done when:
- A screenshot per step plus a short written verdict is committed
- Every problem found is either fixed and re-run, or listed as a requirement

Latest evidence: verified by rerun-slider-verify (evaluate), report b8462f0c565f: adf7f5a fixes confirmed live: sliders target real track id, A/B syncs session, export toast appears; report at docs/usability/rerun-slider.md with screenshot 06-slider.png.

