# Phase-1 close evaluation — R-011, R-012, R-013, R-014, R-015, R-016, R-030

Scope: this close-evaluation document only. It summarises already-collected
evidence verbatim; it does not add new numbers and does not re-run probes.
Residual probes are covered by a parallel task.

Evidence scale: tiny — shipped pytest suite plus an independent probe at
2s @ 16 kHz. No full-size, network, or real-song run was performed for
this document.

## Verbatim recorded evidence

- pytest: `48 passed, 1 skipped` (tests/test_synth.py, test_separate.py,
  test_descriptors.py, test_detect.py, test_loader.py, test_acquire.py).
- sep-fix3 final green: `tests/test_separate.py 13 passed exit 0`; full
  suite `48 passed 1 skipped exit 0` (si_sdr zero-ordering fix: zero
  estimate now `-inf`, perfect ref `+inf`).
- Independent probe (2s@16kHz): synth determinism byte-identical for
  seed 42 `drums.wav` (`True`), 6 labels; instrument detection
  `26/30=86.7%` on seeds 10-14 (keys 3/5, bvox 3/5, others 5/5);
  loader loaded 16kHz WAV resampled to 22050 shape `(44100,1)`;
  acquire `validate_item` offline: good CC0 item `refusals=[]`,
  CC-BY-NC refused, `http://` refused, bad sha256 refused.
- CLI: `python3 -m mixer --help` works (subcommands synth/info/detect).
- Wheel: prebuilt `dist/mixer-0.1.0-py3-none-any.whl` (23K) exists;
  pack-verify2 recorded sha256
  `08b32798b7adb025784996d8da98da4d39008f65dcc029c11ca340c639042a21`,
  fresh-venv creation `FAILED (ensurepip missing)` with documented
  `pip --target` fallback smoke exit 0.

## Per-requirement verdicts

### R-011 — Data acquisition (offline licence gate)

Evidence: acquire `validate_item` offline probe above (good CC0
`refusals=[]`; CC-BY-NC, `http://`, and bad sha256 refused), plus
tests/test_acquire.py within the `48 passed, 1 skipped` suite.

Verdict: PASS on the recorded offline probe. No network fetch was
measured in this evidence set.

### R-012 — Synthetic session generator

Evidence: independent probe (2s@16kHz) — synth determinism
byte-identical for seed 42 `drums.wav` (`True`), 6 labels; plus
tests/test_synth.py within the `48 passed, 1 skipped` suite. CLI
`python3 -m mixer --help` works (subcommands synth/info/detect).

Verdict: PASS on the recorded probe. Determinism is demonstrated for
seed 42 only in the probe evidence cited; no broader seed sweep is
claimed here.

### R-013 — Separation pipeline

Evidence: sep-fix3 final green — `tests/test_separate.py 13 passed
exit 0`; full suite `48 passed 1 skipped exit 0` (si_sdr zero-ordering
fix: zero estimate now `-inf`, perfect ref `+inf`).

Verdict: **synthetic-only. Real free-licence songs NOT measured
(manifest items=[]; human licence review gate). Do NOT claim real-song
separation.**

SI-SDR numbers are not duplicated here; see
[docs/separation.md §6](separation.md) for the R-013 SI-SDR numbers.

### R-014 — Stem loader

Evidence: independent probe (2s@16kHz) — loader loaded 16kHz WAV
resampled to 22050 shape `(44100,1)`; plus tests/test_loader.py within
the `48 passed, 1 skipped` suite.

Verdict: PASS on the recorded probe. Only the single recorded
16kHz→22050 case is cited; no other format/rate combination is claimed
here.

### R-015 — Instrument detection

Evidence: independent probe (2s@16kHz) — instrument detection
`26/30=86.7%` on seeds 10-14 (keys 3/5, bvox 3/5, others 5/5); plus
tests/test_detect.py within the `48 passed, 1 skipped` suite.

Verdict: **synthetic-only, with the ARCHETYPES disclaimer (test
sessions are synthetic, not real recordings).** The `26/30=86.7%`
figure must not be read as real-recording accuracy.

### R-016 — Reference descriptors

Evidence: tests/test_descriptors.py within the `48 passed, 1 skipped`
suite. No separate descriptor probe numbers are recorded in the
evidence set for this document, and none are invented here.

Verdict: PASS as far as the recorded suite result goes (included in
`48 passed, 1 skipped`). No numeric descriptor values are claimed in
this document.

### R-030 — Cross-platform packaging

Evidence: wheel `dist/mixer-0.1.0-py3-none-any.whl` (23K) exists;
pack-verify2 sha256
`08b32798b7adb025784996d8da98da4d39008f65dcc029c11ca340c639042a21`;
fresh-venv creation `FAILED (ensurepip missing)` with documented
`pip --target` fallback smoke exit 0. CLI `python3 -m mixer --help`
works (subcommands synth/info/detect).

Verdict: **Linux-only. No macOS/Windows native run, no release
published.**

What IS present: `formula/mixer.rb`, `.github/workflows/package.yml`
3-OS matrix, and README install steps. Full wheel evidence is not
duplicated here; see
[docs/phase1-evaluation-r030d.md](phase1-evaluation-r030d.md) for the
R-030 wheel evidence.

## Overall

Phase-1 evidence at tiny scale (2s@16kHz probe + shipped pytest
`48 passed, 1 skipped`) supports R-011, R-012, R-014, R-016 on the
recorded cases, supports R-013 and R-015 only as synthetic-only
results with the limits stated above, and supports R-030 only as a
Linux-local wheel/CLI result with no native macOS/Windows run and no
published release.
