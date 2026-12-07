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
