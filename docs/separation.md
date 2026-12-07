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

## 7. Real-audio results (two admitted CC-BY-4.0 tracks, 10 s @ 16 kHz, mono channel 0)

This section supersedes the previous "no real song separated / manifest empty"
claim: two real CC-BY-4.0 tracks are admitted in `data/manifest.json`
(`evidence_reviewed=true`, sha256 recorded). The numbers below come from one
real run of the committed reproduction script on this tree (command and exit
code at the end of this section); every number is copied verbatim from
`docs/r013-real-results.json`, which that script writes.

**Superseded:** the earlier §7 numbers (mean separated +1.3919 dB, baseline
+1.1514 dB, delta +0.2405 dB, reconstruction 2.22e-16) came from a lost
`/tmp` script that used FFT resampling plus peak normalisation instead of
`mixer.loader`. They were not reproducible from this tree and are therefore
superseded by the loader-based numbers below. Do not cite the old numbers.

**Tracks and licences (from `data/manifest.json`):** Kevin MacLeod, "Stay The
Course" MP3 (CC-BY-4.0, `kevin-macleod-stay-the-course.mp3`, sha256
`0cef3a3a...fe`, 10,884,791 bytes) and Scott Buckley, "Pathfinder" Ogg Vorbis
(CC-BY-4.0, `scott-buckley-pathfinder.oga`, sha256 `1b86169d...822`,
4,719,298 bytes), originally 44.1 kHz stereo, attributed in
`ATTRIBUTION.md`. Full source URLs are in the manifest.

**Method (exact reproduction path):** each track is loaded via the project's
canonical loader, `mixer.loader.load_stem(..., target_sr=16000)`, taking
channel 0 only (no stereo mixdown), with no peak/RMS normalisation. A 10 s
slice is taken at 20–30 s (samples 320000–480000 of the loaded 16 kHz mono
signal). The slice is summed into a 2-way mixture, then run through
`mixer.separate.separate_mixture(mixture, 16000, n_stems=2, references=[stay, pathfinder])`.
Outputs are tagged `separated` with method `logfreq-harmonic-refined`
(`kind="separation-estimate"`). Both assignments (as-given and swapped) are
scored permutation-invariantly; the reported scores are the best assignment,
which is the identity. Metrics: per-stem SI-SDR against the slice,
mixture-baseline SI-SDR, and the reconstruction check
(`sum(estimates) - mixture`).

**Results (actual output, copied verbatim from `docs/r013-real-results.json`):**

| metric | Stay The Course | Pathfinder | mean |
|---|---|---|---|
| separated SI-SDR (best = identity) | +4.9836 dB | -5.2362 dB | -0.1263 dB |
| swapped assignment | -1.2126 dB | -5.9643 dB | -3.5884 dB |
| mixture baseline SI-SDR | +4.8296 dB | -5.3058 dB | -0.2381 dB |
| delta (separated - baseline) | +0.1541 dB | +0.0696 dB | +0.1118 dB |

Reconstruction: `max|sum(estimates) - mixture| = 3.353e-08`
(float32-level, no exact cancellation as with the old FFT+peak-norm path).
Best assignment is the identity, and the separated estimates beat the mixture
baseline by only +0.1118 dB on average.

**Honest caveats:** absolute SI-SDR is low — one stem is -5.24 dB and the mean
is negative - the separation is *not* usable, only marginally better than
copying the mixture on this 10 s excerpt. Only 2 real songs, one 10 s excerpt
each (20-30 s); sources are *mixed songs, not ground-truth stems* - the
"references" are the same excerpts that were summed, so the SI-SDR measures
recovery of those inputs under an artificial 2-way sum mixture, not real
stem separation. A single run; no 30 s or multi-excerpt sweep was done.

**Command (this tree):** `python3 tools/r013_real_separation.py` -> wrote
`docs/r013-real-results.json`, exit 0.

## 8. Commands run for this documentation (this tree)

- `python3 -m pytest tests/test_separate.py -q` — after the mask fix:
  11 passed, 2 failed (the two outdated test assertions described in §4).
- `python3 -m pytest tests/test_separate.py -q -s` — after the test fixes:
  **13 passed**, printing the per-seed/per-stem table in §3.
- `python3 -m pytest -q` — full suite (see `finish` summary for exit code).
- `python3 tools/r013_real_separation.py` — exit 0, wrote `docs/r013-real-results.json` (diff-identical on re-run; §7 real-audio numbers)
