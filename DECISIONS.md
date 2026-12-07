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
