# DECISIONS.md — multitrack-ai-mixer

## D-001: Fix R-020 and R-040 sequentially, not in parallel
Date: 2026-12-07 (wake-up 111)
Both fixes touch the same test suite area (tests/test_targeting.py, tests/test_processed.py) and risk merge conflicts. Running them in separate parallel copies would create conflicting changes. Decision: run R-020 fix first (code + test fixture), then R-040 fix in next wake-up. Reverse: if time permits, split into truly independent file sets.

## D-002: R-020 fix approach — minimal branch insertion
Date: 2026-12-07
The existing _solve_centroid_gain() function (lines 152-263) already implements a closed-loop solver within ±12 dB. Rather than rewrite the targeting loop, insert a single `if target_kind == 'spectral_centroid_hz'` branch before the _step_size() call. This is the smallest possible change. The test fixture fix (wrapping numpy arrays in _stem_from_audio()) is a separate one-line-per-call change. Both are independently verifiable.

## D-003: R-040 approach — per-stem-type baselines already written
Date: 2026-12-07
The previous fix-r040 agent already rewrote mixer/processed.py with compute_baselines(), SessionBaseline per-type dicts, and processed_score() with per-type comparison. The code is committed (d938f5f). The remaining work is to run eval_r040.py and calibrate the THRESHOLD constant (currently 0.4) to achieve TP≥80% / FP≤15%. This is a calibration task, not a rewrite.