# R-047 build note (fix3) — stale loudness label + proof

Date: 2026-12-07. Scope: label fix only; no redesign, `mixer/engine.py` untouched, release assets untouched.

## Change
- `mixer/__main__.py` `run_render` lines 138/140 only: `loudness_model` (top-level and `master.*`) from `k-weighting-lite (not BS.1770 gated)` to `ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)`.
- Gate params verified in code: `mixer/descriptors.py:bs1770_integrated_lufs` — 400 ms blocks, absolute -70 LUFS, relative -10 LU. Brief said -20 LU; shipped code uses -10 LU, recorded as actual in DECISIONS.md. No gate change made.
- Out of scope: per-track ungated balance (`compute_balance` band shares) unchanged.

## Commands (to run)
```
python3 -m pytest tests/test_gated_default_r047.py -q
python3 -m mixer run --stems data/cache/clavier-music-relaxing-piano-351844-Relaxing-piano-music-351844.wav --out /tmp/r047-real --sr 48000
python3 docs/real-music/measure.py /tmp/r047-real/master.wav --json
sha256sum /tmp/r047-real/master.wav release/listening-pack/after-master.wav docs/real-music/run/master.wav
```

## Numbers
- Pre-edit (measured this run): `release/listening-pack/after-master.wav` and `docs/real-music/run/master.wav` both: -14.0 LUFS, -2.07 dBTP, 48000 Hz, 60.696 s, sha256 `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f`.
- Post-edit small test and real rerun: see finish summary / test output attached at submission (values recorded from actual runs, not pre-filled here).
- Hash verdict: expected identical `ad4a0f5d...` if rerun reproduces shipped master bit-exactly (label change does not affect audio). Verdict reported from actual `sha256sum` output.

## Files
- Changed: `mixer/__main__.py` (2 lines), `DECISIONS.md` (appended entry)
- Added: `tests/test_gated_default_r047.py`, `docs/verification/r047-build-note.md` (this file)
- Not touched: `mixer/engine.py`, `release/listening-pack/*`, `docs/real-music/run/*` (rerun output to /tmp)
