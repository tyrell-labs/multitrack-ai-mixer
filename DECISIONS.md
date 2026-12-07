# Decisions

## 2026-12-07 — Wake-up 114
- R-020 and R-040 are code-complete but UNVERIFIED. Queen has no run tools, and the last
  evaluate agent (eval-r020) hit its step limit before running anything. Assigned one cheap
  evaluate agent (verify-r020-r040) to actually execute the tests and report pass/fail with
  numbers. No further code changes until measured results exist.
- Decision: do not start Phase 4 (R-032–R-035) until R-040 (must, phase 4) is verified, since
  it is a must-have in the same phase. R-020 is "should" and lower risk.

## 2026-12-07 — Wake-up 116
- Root causes now diagnosed: R-020 fails with ValueError inhomogeneous shape because
  mixer/targeting.py assigns master_mix() (returns (audio,info) tuple) directly to mixed and
  passes bare arrays/tuple to reference_descriptors(); also _solve_centroid_gain builds
  StemData(mix, sample_rate, "mix", {}) positionally — check/fix signature. Fix is mechanical
  (unpack tuple, wrap with _stem_from_audio).
- R-040 evaluation timed out at 120s: partial dry-stem probe showed high FP risk without
  baseline, and tests/test_processed.py apply_reverb uses np.convolve (110k x 26k IR) which
  is O(n*m) and likely the bottleneck. Fix by FFT convolution (mathematically equivalent)
  and profiling processed_score; do not weaken thresholds.
- Assigned two parallel narrow tasks on disjoint files. No Phase-4 work until R-040 verified.

## 2026-12-07 — Wake-up 118
- Queen re-inspected confirmatory facts: mixer/loader.py StemData fields are
  (audio, sample_rate, channels, source_path, provenance), so any positional
  StemData(mix, sr, "mix", {}) construction is wrong and must become keyword form
  (channels=int(audio.shape[1])). mixer/engine.py master_mix/apply_chain return (audio, info)
  tuples, so callers in mixer/targeting.py must unpack them and pass _stem_from_audio(...)
  StemData to reference_descriptors, never bare arrays/tuples.
- Decision (default, reversible): fix callers, not the engine signature — R-017/R-018/R-019
  are verified against the (audio, info) return, so changing it would break verified code.
- Assigned two parallel narrow fixes on disjoint files: fix-r020c owns only
  mixer/targeting.py (R-020); fix-r040c owns only mixer/processed.py,
  tests/test_processed.py, eval_r040.py (R-040), replacing np.convolve reverb with FFT
  convolution and reporting exact TP/FP. Thresholds in tests are not to be weakened.
- Other "done, waiting for a test" items (R-011, R-012, R-014, R-015, R-016, R-030) and
  Phase 4 (R-032–R-035) are deferred to the next wake after these two blockers are measured,
  to keep each wake to at most two assignments and avoid untested stacking.

## 2026-12-07 — Phase 4 closeout (R-032–R-035)
- (a) `docs/phase4.md` R-032/R-034 tables corrected to the verbatim output of `python3 -m pytest tests/test_enhance.py -v -s` (5 s/stem at 22050 Hz, synth seed 42, degradation seed 99, exactly as in `tests/test_enhance.py`); the previous invented table (drums SNR 16.30→16.42, dist 0.9569→0.9507, and guard drums 1.343 cents / 0 new-note frames) was deleted. Actual verbatim run: drums SNR 1.114→0.704 dB, dist 0.9232→1.0586 (both worsened; bass/keys/pad/guitar-lead/bvox both-improved = 5/6 = 83.3%, meets R-032 >=80%); guard pitch/onset pass on all 6 (max 5.866 cents, 0.000 ms) but drums has 183 new-note frames, not 0. R-033 NOT-implemented verdict and R-035 mock section kept, numbers updated; combined 9-test run green.
- (b) `_GATE_MIN = 0.05` confirmed in `mixer/enhance.py` (quiet-frame broadband gate minimum gain).
- (c) Root scratch/diagnostic files deleted (+ `test_r020.py.bak`): diag_guard2.py, diag_pad.py, diag_r020.py, diag_r040.py, diag_step1.py, diag_step1b.py, diag_step1c.py, diagnostic.py, eval_r040.py, probe1.py, probe2.py, probe_verify.py, r040_search.py, sweep2.py, sweep_enhance.py, test_import.py, test_r020.py. Verified nothing under `mixer/`, `tests/`, `pyproject.toml` or `.github/` imports/references them (only a prose comment mentioning the historical `test_r020.py` in `mixer/targeting.py` remains).

## 2026-12-07 — Release v0.1.0 (phase 5) despite R-013 failed
- Decision: release v0.1.0 for phase 5 even though R-013 is failed. R-013 is
  should-priority (phase 1), so it is non-blocking: all 24 must-haves are
  verified (32 of 33 requirements overall verified, 1 failed — R-013).
- Reason: the blocking gate for R-013's real-song part is a human
  licence-review gate — a human must open `evidence_url`, confirm the
  licence applies to that exact file, and only then set
  `evidence_reviewed=true` — which an agent cannot perform and must not
  fake. `data/manifest.json` therefore remains empty (`"items": []`) and
  no audio was downloaded.
- Reversal: a human admits a candidate via the checklist in
  `research/r013-candidates.md` (candidate 2, "Stay The Course" by Kevin
  MacLeod, CC-BY-4.0), then separation is re-run on the real song.

## 2026-12-07 — Wake-up 181 — UI transport STOPPED per ELDON, documented limitation
- ELDON instruction: R-028/R-042 already failed in 4 build attempts (wake 179/180
  ui-transport burned 42 steps, wrote no files), new ui-transport task NOT started.
  Do NOT repeat the monolithic approach (edit 14k mixer/report.py to add full Web Audio
  graph + Playwright signal tests in one task).
- Decision: record R-028 v2 / R-042 as a documented limitation (docs/ui-limitation.md),
  keep the verified static report + CLI as the shipped surface, and move effort to
  other open requirements in this wake (R-045: replace the unverifiable Pixabay
  Clavier item with a fetchable Wikimedia Commons item; R-046: log the UI gap as a
  found problem). Requirements R-028/R-042 stay in_progress — NOT claimed verified.
- Reversal: a future wake re-attempts transport ONLY as a standalone new file
  (e.g. mixer/ui/player.html, not report.py), one control at a time, with a
  pre-written tiny Playwright script first. No agent in this wake touches
  mixer/report.py.

## 2026-12-07 — Wake-up 192
- (a) Per ELDON instruction, no repeat of the monolithic interactive-UI build for R-028/R-042/R-043 — limitation in docs/ui-limitation.md accepted, work moves to other requirements.
- (b) R-030/R-044 still blocked on the user dispatching the two Actions workflows (Package + macOS app) from the GitHub UI (no sandbox access). Formula stamped locally for v0.1.1: url https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl, sha256 45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055; see docs/r030-fix-evidence.md. No live run URLs exist yet.
- (c) R-045 human_signoff for 3 manifest items (Clavier CC0, MacLeod CC-BY, Buckley CC-BY) still pending a human.
