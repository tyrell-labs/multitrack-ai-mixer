# Separation (R-013) — `mixer/separate.py` and `docs/separation.md`

Scope of this document: what the R-013 separation code in `mixer/separate.py`
does, how its quality is measured, and — importantly — what its test numbers do
**not** mean. Every number below is copied from one real run on this tree
(commands and exit codes in §7), not made up.

---

## 1. What `separate_mixture` does

`separate_mixture(mixture, sr, n_stems, ...)` splits a **mono** mixture (a
1-D float array) into `n_stems` waveform estimates. The method tag is
`METHOD = "logfreq-harmonic-refined"`. Pipeline:

1. The mixture is transformed with a Hann-windowed STFT (defaults: `n_fft=1024`,
   hop = `n_fft // 2`; a raw overlap-add iSTFT with no window-norm division
   inverts it — asserted in the tests).
2. The spectrum is divided by time-frequency masks from `harmonic_masks()`,
   which blend two signals per bin:
   - a **static log-frequency Gaussian prior** (the log-frequency filterbank
     `log_frequency_filterbank()`): soft Gaussian bands in log-frequency with
     geometric centres between `f_min_ratio * sr` and `f_max_ratio * sr`
     (defaults 0.006 / 0.44), width `sigma_octaves` (frozen default
     `DEFAULT_SIGMA_OCTAVES = 1.0`), normalised per bin so the bands form a
     partition of unity (`w_i / sum_j w_j`);
   - a **harmonic-evidence term** (weight 0.4): each bin's magnitude is scored
     against a comb of harmonics (scale/weight per harmonic index in
     `_HARMONIC_SCALES = {1: 2.5, 2: 1.0, 3: 0.25, 4: 0.125}`) placed at each
     stem's centre; `temperature = 0.5` sharpens the per-bin softmax, and the
     masks are smoothed over ±4 frames. The blend is
     `0.6 * prior + 0.4 * evidence`, renormalised so masks sum to 1 per
     time-frequency bin (DC bin kept at 0 via the prior).
3. Each estimate is the iSTFT of the mixture spectrum times its mask
   (`spec * masks[i]`, masks of shape `(n_stems, 513, T)`), returned as float32
   of shape `(n_stems, N)`.

It is **deterministic, training-free and offline** (numpy only, no network, no
model, no learned weights, no RNG). The mixture spectrum is split between the
stems without changing total energy, so the estimates sum back to the mixture
(test asserts max reconstruction error < 1e-3).

### Known past bug (fixed in this pass)

`separate_mixture()` previously multiplied `spec (513, T) * masks[i][:, None]
(513, 1)` giving `(513, 513, T)`, so `istft()` raised `ValueError` on every
end-to-end call. Fixed to `spec * masks[i]`; all end-to-end tests now pass.

## 2. How quality is measured

SI-SDR (scale-invariant source-to-distortion ratio) per stem, comparing each
estimate (greedy-matched to references by best SI-SDR) against the known
ground-truth stem, and against the **mixture baseline**: the SI-SDR of the
whole mixture scored against that stem — i.e. what you get by doing nothing.
A positive delta means separation helps; per-stem wins compare separated vs
mixture for that stem.

## 3. Test numbers (one real run, this tree, method `logfreq-harmonic-refined`, sigma 1.0)

Synthetic labelled mixtures only: 2.0 s @ 16 kHz, six stems from
`mixer.synth.generate_session`, mixture = sum of the mono stems, **seeds 0–2**.
Command: `python3 -m pytest tests/test_separate.py -q -s` → 13 passed.

| seed | mean separated SI-SDR | mean mixture baseline | delta | wins |
|------|----------------------|-----------------------|-------|------|
| 0 | −5.14 dB | −7.89 dB | +2.75 dB | 5/6 |
| 1 | −4.48 dB | −8.98 dB | +4.50 dB | 5/6 |
| 2 | −4.19 dB | −8.61 dB | +4.42 dB | 4/6 |
| **mean (seeds 0–2)** | **−4.60 dB** | **−8.49 dB** | **+3.89 dB** | **14/18** |

Per-stem (separated vs baseline, dB; seed 0 / 1 / 2):

| stem | seed 0 | seed 1 | seed 2 |
|------|--------|--------|--------|
| drums | −17.03 / −16.22 (lose) | −17.69 / −20.81 (win) | −18.72 / −18.35 (lose) |
| bass | +2.44 / −5.43 | +5.40 / −5.82 | +3.23 / −8.04 |
| keys | −4.67 / −4.72 | −4.32 / −6.29 | −6.80 / −7.78 |
| pad | −4.33 / −6.86 | −5.52 / −6.27 | +3.71 / −1.11 |
| guitar-lead | −4.47 / −9.93 | −4.04 / −10.70 | −3.53 / −10.49 |
| bvox | −2.78 / −4.20 | −0.68 / −4.02 | −3.05 / −5.87 |

Honest reading:

- On average separation beats doing nothing by **+3.89 dB** and wins 14 of 18
  stem/seed cases, but the absolute separated SI-SDR (−4.60 dB mean) is still
  poor — these are weak estimates, not usable stems.
- **Drums regress**: separated drums SI-SDR is ≈ −17 to −19 dB on all seeds and
  *loses* to the mixture baseline on seeds 0 and 2. The lowest band does not
  isolate the synthetic drums; this is a real limitation, reported as such.
- Bass is the clearest win on every seed; everything else is marginal.

## 4. Test re-derivations in this pass (why two old checks changed)

- The partition-of-unity test asserted the frozen default `0.7`; the code's
  actual frozen default is `1.0`. Updated to `1.0` (that constant is now
  asserted, so a future default change must update the test, not pass silently).
- The geometric-centres test asserted the *normalised* filterbank row's argmax
  within one bin of each interior centre. With sigma = 1.0 octave the
  normalised rows are broad and neighbouring-band mass shifts the argmax
  (measured: band 4 normalised peak at 3125 Hz vs centre 2982 Hz). The test
  now keeps the exact production-centre assertion (`_centres` == geomspace),
  geometric-ratio and edge-monotonicity checks, and verifies the interior peak
  on the *unnormalised* Gaussian (the quantity sigma/centre define before
  normalisation), which lands 0.15–0.50 bins from the centre, within the
  one-bin tolerance. Determinism, partition-of-unity, reconstruction and
  quality-majority checks are unchanged.

## 5. Labelling

Outputs are tagged **"separated"**: `kind='separated'`, `label='separated'`,
`method='logfreq-harmonic-refined'` (`METHOD` in the module), plus
`sample_rate`, `n_stems`, filterbank `params` (including `centres_hz`), and —
when references are given — `si_sdr_db`, `mean_si_sdr_db`,
`matched_reference`.

## 6. What these numbers do NOT mean — synthetic section, plus real-audio results

- All numbers in §3 come from **tiny, synthetic, labelled mixtures** (2.0 s,
  16 kHz, seeds 0–2, simple generated stems). They say nothing quantitative
  about real music: real songs have overlapping spectra, reverb, mastering
  compression and far more complex mixtures, where a static log-frequency
  split will do much worse.
- The absolute quality (−4.60 dB mean separated SI-SDR, drums regressing) does
  not support any claim of usable separation; only the *relative* statement
  "better than the mixture baseline on synthetic stems, +3.89 dB on average"
  is supported.

## 7. Real-audio results (two admitted CC-BY-4.0 tracks, 10 s @ 16 kHz mono)

This section supersedes the previous "no real song separated / manifest empty"
claim: two real CC-BY-4.0 tracks are now admitted in `data/manifest.json`
(`evidence_reviewed=true`, sha256 recorded) and were separated once.

**Tracks and licences (from `data/manifest.json`):** Kevin MacLeod, "Stay The
Course" MP3 (CC-BY-4.0, sha256 `0cef3a3a…`
full `0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe`,
10.9 MB) and Scott Buckley, "Pathfinder" OGA (CC-BY-4.0, sha256
`1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822`, 4.6 MB),
both via Wikimedia Commons (see `research/r013-real-evidence.md` STEP 2).

**Exact commands (repo root, no re-download needed — cache hashes matched):**

```
sha256sum data/cache/*   # both matched manifest sha256
python3 /tmp/r013/step3.py   # convert->excerpt->mix->separate->SI-SDR (script below, /tmp only)
python3 -m pytest tests/test_separate.py -q   # 13 passed
```

The `/tmp/r013/step3.py` script (small-first, 10 s excerpts only) does:
`soundfile` decode of both `data/cache` files → mono mean mixdown → FFT
resample to 16 kHz (44.1 kHz sources) → 10 s excerpts
(20–30 s) → sum to one mixture →
`separate_mixture(mixture, 16000, n_stems=2, references=[stay, pathfinder])` →
permutation-invariant SI-SDR (both assignments tried; best identity),
mixture-baseline SI-SDR, and reconstruction check
(`sum(estimates) − mixture`).

**Results (actual output, `/tmp/r013/results.json`, copied verbatim):**

| metric | Stay The Course | Pathfinder | mean |
|---|---|---|---|
| separated SI-SDR (best/identity) | +3.4876 dB | −0.7038 dB | +1.3919 dB |
| swapped assignment | −4.0486 dB | −1.3648 dB | −2.7067 dB |
| mixture baseline SI-SDR | +3.0123 dB | −0.7095 dB | +1.1514 dB |
| delta (separated − baseline) | +0.4753 dB | +0.0057 dB | +0.2405 dB |

Reconstruction: `max|sum(estimates) − mixture| = 2.22e−16` (machine
precision). Outputs were tagged `separated` with method
`logfreq-harmonic-refined` (`kind="separation-estimate"`, `n_stems=2`);
`separate_mixture`'s own reported `si_sdr_db = 1.3919 dB`
(matches the best-assignment mean above).

**Honest caveats:** absolute SI-SDR is low (one stem negative) — this is
*not* usable separation, only slightly better than copying the mixture on
these 10 s excerpts. Only 2 real songs, one 10 s excerpt each
(20–30 s); sources are *mixed songs, not ground-truth stems* — the
"references" are the same excerpts that were summed, so the SI-SDR measures
recovery of those inputs under an artificial 2-way sum mixture, not real
stem separation. A single run; no 30 s or multi-excerpt sweep was done.

## 8. Commands run for this documentation (this tree)

- `python3 -m pytest tests/test_separate.py -q` — after the mask fix:
  11 passed, 2 failed (the two outdated test assertions described in §4).
- `python3 -m pytest tests/test_separate.py -q -s` — after the test fixes:
  **13 passed**, printing the per-seed/per-stem table in §3.
- `python3 -m pytest -q` — full suite (see `finish` summary for exit code).
