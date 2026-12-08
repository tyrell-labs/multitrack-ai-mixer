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

## 2026-12-08 — Micro wrap-up (R-047/R-045): measure + copy proof, no mixer re-run

Scope: measure + copy only. No mixer re-run; `mixer/__main__.py`, `mixer/engine.py`, `mixer/profiles.py`, schemas, `release/assets/*` untouched. No new audio generation.

### Label already fixed in HEAD
`mixer/__main__.py` lines 66/76 (and JSON fields 138/140) already emit the gated string in HEAD — no edit needed:
- Line 66: `f"Master target: {plan['master']['target_lufs']} LUFS (ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)), max true peak {plan['master']['max_true_peak_db']} dBTP"`
- Line 76: `"1. **Channel EQ / gain** to "+str(plan['master']['target_lufs'])+" LUFS (ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate))"`
- Lines 138/140: `"loudness_model":"ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)"` (both `master.loudness_model` and top-level).

### Grep proof (`grep -rn "k-weighting-lite" mixer/ docs/real-music/run-r047/ --exclude-dir=__pycache__`)
Exact hits (2, both outside owned scope):
```
mixer/profiles.py:33:        Target loudness in LUFS (k-weighting-lite).
mixer/schemas/profile.schema.json:22:      "description": "Target loudness in LUFS for the profile (k-weighting-lite)."
```
No hits in `mixer/__main__.py`, `mixer/engine.py`, or `docs/real-music/run-r047/`. Residuals are profile-default/schema descriptions, not emitted in mix-plan/master outputs; documented by scope-waiver line appended to DECISIONS.md. Those files left unchanged to avoid schema drift. (Unfiltered `grep -rn` also hits a stale `mixer/__pycache__/profiles.cpython-312.pyc` binary, ignored via .gitignore.)

### Test
`python3 -m pytest tests/test_gated_default_r047.py -q` → `1 passed in 0.06s` (exit 0).

### Real-run measurement (reused shipped master, measure only)
`python3 docs/real-music/measure.py docs/real-music/run-r047/master.wav --json`:
```json
{
  "file": "docs/real-music/run-r047/master.wav",
  "sample_rate": 48000,
  "channels": 2,
  "duration_s": 60.696,
  "integrated_lufs": -14.0,
  "true_peak_dbtp": -2.07,
  "sample_peak_dbfs": -2.09,
  "target_lufs": -14.0,
  "lufs_ok": true,
  "target_dbtp_max": -1.0,
  "dbtp_ok": true
}
```
LUFS −14.0 (target −14.0, ok), dBTP −2.07 (max −1.0, ok), 48 kHz stereo, 60.696 s. Copy verified identically: `measure.py release/listening-pack/after-master.wav --json` returns same LUFS/dBTP/sr/duration.

### Gate params (as shipped)
-70 LUFS absolute, −10 LU relative (below ungated mean), 400 ms blocks (75% overlap / 100 ms step) — per DECISIONS.md 2026-12-07 entry; brief's −20 LU does not match shipped code and was not changed.

### Copy proof (sha256, all identical)
```
ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f  docs/real-music/run-r047/master.wav
ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f  release/listening-pack/after-master.wav
ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f  docs/real-music/listening-pack/after-master.wav
```
Copied via `cp docs/real-music/run-r047/master.wav` to both destinations. Note: `git show HEAD:...` hashes differed (release: ad4a0f5d… already equal in HEAD; docs listening-pack HEAD: 906ed023…), so the docs copy is the only git-tracked change from this wrap-up.

### Git status (untouched proof)
`git status --porcelain -- release/assets release/listening-pack/before-input.wav` → empty (untouched). Full `git status --porcelain` after wrap-up:
```
 M REQUIREMENTS.md
 M docs/real-music/listening-pack/after-master.wav
 M requirements/requirements.json
 M DECISIONS.md
 M docs/verification/r047-build-note.md
```
(`REQUIREMENTS.md`/`requirements/requirements.json` modifications pre-date this task; not made here. `release/listening-pack/after-master.wav` shows no diff because HEAD already had the identical hash.)
