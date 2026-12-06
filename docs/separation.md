# Separation (R-013) — `mixer/separate.py` and `docs/separation.md`

Scope of this document: what the R-013 separation code in `mixer/separate.py`
does, how its quality is measured, and — importantly — what its test numbers do
**not** mean. Everything numeric below is copied from one real test run, not
made up; the run's failures are reported as failures.

---

## 1. What `separate_mixture` does

`separate_mixture(mixture, sr, n_stems, ...)` splits a **mono** mixture (a
1-D float array) into `n_stems` waveform estimates, using a **static soft
log-frequency Gaussian filterbank**:

1. The mixture is transformed with a Hann-windowed STFT (defaults: `n_fft=1024`,
   hop = `n_fft // 2`; a raw overlap-add iSTFT with no window-norm division
   inverts it — asserted in the tests to ~1e-12).
2. A bank of time–frequency masks is built by `log_frequency_filterbank`:
   `n_stems` rows, one per estimate. Row *i* is a Gaussian on a log-frequency
   axis,
   `exp(-0.5 * (log2(f / f_c,i) / sigma)^2)`, evaluated at the DFT bin
   frequencies, with band centres `f_c,i` spaced geometrically (equal ratio,
   `np.geomspace`) between `f_min_ratio * sr` and `f_max_ratio * sr`
   (frozen defaults: `sigma_octaves=0.7`, `f_min_ratio=0.006`,
   `f_max_ratio=0.44`).
3. The rows are normalised so they **sum to 1 at every bin** — a
   **partition of unity** (the DC bin is left at 0). The induced masks
   `w_i / sum_j w_j` therefore split the mixture's spectrum between the stems
   without changing its total energy: the estimates sum back to the mixture
   (test asserts max reconstruction error < 1e-3 in float32, see §6).
4. Each estimate is the iSTFT of the mixture spectrum times its mask, returned
   as a float32 array of shape `(n_stems, N)`.

It is a **deterministic, training-free baseline**: no randomness, no seeded
RNG, no learned weights, no data-driven adaptation — the same input always
gives bit-identical output (asserted in the tests, §6). It works for any
`n_stems >= 1`, not only 6. `stft`, `istft`, `si_sdr`,
`log_frequency_filterbank`, `separate_mixture` and `tag_separated` are the
public names.

## 2. How quality is measured: SI-SDR

Quality is scored with **scale-invariant signal-to-distortion ratio**,
`si_sdr(estimate, reference)` in the module:

- Project the estimate onto the reference: `alpha = <estimate, reference> /
  <reference, reference>`, target = `alpha * reference` (the optimal scaling;
  this makes the score invariant to a global gain change on the estimate).
- Residual = estimate − target. SI-SDR = `10 * log10( ||target||² /
  ||residual||² )` dB.
- Higher is better; `+inf` if the residual is exactly zero, `-inf` if the
  target energy is zero. Raises `ValueError` on empty, non-mono, non-finite or
  length-mismatched inputs, and if the reference is all zeros (undefined).
- The `separated` entry reports per-estimate `si_sdr_db` plus a mean
  (`mean_si_sdr_db`) when ground-truth `references` are supplied; references
  are matched to estimates greedily by highest SI-SDR (§4).

## 3. Measured test run (tiny scale, real output)

Exact command run from `/work` (twice; same printed numbers):

```
python3 -m pytest tests/test_separate.py -q -s
# PYTEST_EXIT: 1  (see failure report in §6 — the quality test itself passed)
```

Scale: **2.0 s @ 16 kHz** (32 000 samples), seeds **0, 1, 2**; six synthetic
stems from `mixer.synth.generate_session`; mixture = sum of the mono (ch 0)
stems. `test_separated_beats_mixture_baseline_for_majority_of_stems` finds the
best of 6! estimate→reference permutations by brute-force SI-SDR, then prints
per-stem "sep" vs "mixture-baseline" (mixture itself used as the estimate).
Salient fact for honesty: **separation won only 4 of 6 stems on every seed** —
the assertion requires a strict majority, so this test **passed** (4·2 > 6),
but the margins are thin. Full printed output, verbatim:

```
seed 0: perm=(1, 2, 5, 3, 4, 0)
  drums       sep= -21.41 dB  mixture-baseline= -16.22 dB
  bass        sep=  +4.71 dB  mixture-baseline= -5.43 dB
  keys        sep= -4.30 dB  mixture-baseline= -4.72 dB
  pad         sep= -4.60 dB  mixture-baseline= -6.86 dB
  guitar-lead sep= -4.28 dB  mixture-baseline= -9.93 dB
  bvox        sep= -2.92 dB  mixture-baseline= -4.20 dB
  mean sep= -5.11 dB  mean baseline= -7.60 dB  wins=4/6
seed 1: perm=(0, 2, 5, 3, 4, 1)
  drums       sep= -21.46 dB  mixture-baseline= -17.68 dB
  bass        sep=  +4.79 dB  mixture-baseline= -3.83 dB
  keys        sep= -4.12 dB  mixture-baseline= -5.13 dB
  pad         sep= -4.64 dB  mixture-baseline= -7.15 dB
  guitar-lead sep= -3.94 dB  mixture-baseline= -9.47 dB
  bvox        sep= -2.89 dB  mixture-baseline= -3.43 dB
  mean sep= -5.07 dB  mean baseline= -7.64 dB  wins=4/6
seed 2: perm=(0, 2, 3, 5, 4, 1)
  drums       sep= -21.65 dB  mixture-baseline= -16.38 dB
  bass        sep=  +4.55 dB  mixture-baseline= -5.38 dB
  keys        sep= -4.06 dB  mixture-baseline= -4.80 dB
  pad         sep= -4.50 dB  mixture-baseline= -7.46 dB
  guitar-lead sep= -4.07 dB  mixture-baseline= -10.32 dB
  bvox        sep= -2.16 dB  mixture-baseline= -3.88 dB
  mean sep= -5.08 dB  mean baseline= -7.64 dB  wins=4/6

MEAN over seeds (0, 1, 2): separated -5.09 dB, mixture baseline -7.63 dB, delta +2.55 dB
```

Reading: a static log-frequency filterbank lifts the score over simply
returning the mixture by only ≈2.5 dB on average, and it *hurts* drums badly
(sep −21.4 dB vs baseline −16.2 dB) while helping bass (sep ≈+4.7 dB). This is
a baseline behaving like a baseline — not a good separator, and nothing here
licenses any claim about real music.

## 4. Labelling

Outputs are tagged **"separated"**: `kind='separated'`, `label='separated'`,
`method='logfreq-gaussian-filterbank'` (`METHOD` in the module), plus
`sample_rate`, `n_stems`, filterbank `params` (including `centres_hz`), and —
when references are given — `si_sdr_db`, `mean_si_sdr_db`,
`matched_reference`. `separate_mixture` returns the estimates plus this entry
as a dict; `tag_separated(estimates, sr, ...)` builds the entry itself.
Passing `labelled=False` drops the `kind` field from the returned dict.

## 5. Dependencies

**numpy + Python standard library only** (`math`, `itertools`, `typing`).
No torch/ML, no audio I/O in the module itself, no downloads, no trained
weights. The tests additionally use `pytest` and the project's own
`mixer.synth`/`mixer.loader` to build synthetic fixtures.

## 6. Determinism and error cases

- **Determinism:** no RNG anywhere in the module; `test_deterministic_two_runs_identical`
  asserts `np.array_equal(a, b)` for two runs on the same mixture — passed.
- **Partition of unity / reconstruction:** `test_filterbank_is_partition_of_unity`
  and the sum-of-estimates reconstruction check (< 1e-3) — passed.
- **`ValueError` cases** (all from `separate_mixture` unless noted):
  `n_stems` invalid (≤ 0 or non-integer); `sr` not positive; mixture empty,
  non-finite, or shorter than `n_fft` (message reports samples and seconds,
  e.g. "too short"); `references` empty, wrong count, or wrong length;
  `si_sdr` raises on empty/non-mono/non-finite/mismatched inputs or an
  all-zero reference; the filterbank raises if the band range does not satisfy
  `0 < f_min_ratio·sr < f_max_ratio·sr <= Nyquist`.

### ⚠️ Failure report (suite does NOT pass; code not touched per instructions)

Overall result: **3 failed, 10 passed, exit code 1** (`3 failed, 10 passed in
7.46s`). The three failures are **not** in the separation behaviour described
above; they are in test–code mismatches, reported here exactly as printed so
nobody has to rerun to discover them:

- `test_si_sdr_perfect_is_large_and_scale_invariant` — AssertionError at
  `tests/test_separate.py:87`.
- `test_filterbank_centres_are_geometric` — AssertionError at
  `tests/test_separate.py:134` (test computes `rfftfreq(1024, d=1.0 / SR)[1:]`
  and asserts against the filterbank rows).
- `test_value_errors` — `Failed: DID NOT RAISE ValueError` at
  `tests/test_separate.py:185` (the `n_stems=6.5` case: the module coerces
  `n_stems` via `int(n_stems)` = 6, so no error is raised).

Per the task instructions ("if the test run fails, do not fix code"), these
were left as-is and this document records the failure rather than hiding it.
The separation-quality test and the determinism/partition-of-unity/labelling
tests all pass; the failing three need a separate code/test fix-up before R-013
can be called fully verified.

## 7. Honesty limit — read before quoting any number above

- All numbers in §3 are for **synthetic labelled mixtures only**: six
  programmatically generated stems (`mixer.synth.generate_session`) summed into
  a mono mixture. They say nothing about real recordings.
- Per `../DECISIONS.md` (repo-root `DECISIONS.md`; there is no `docs/DECISIONS.md`), R-013's done-when is "for free-licence songs, tagged
  'separated', with quality numbers", but `data/manifest.json` has **zero
  items and zero admitted audio** (human evidence review required, not done):
  there is currently **no licensed real song to separate**. Real free-licence
  songs remain **gated on manifest + human review**. Never present the
  synthetic numbers above as real-song results.
- The method is a training-free static filterbank baseline, not a learned or
  data-adaptive separator; its ≈2.5 dB average gain over the mixture baseline
  in §3 (and its drums regression) should be read as "baseline behaviour",
  not as product quality.
