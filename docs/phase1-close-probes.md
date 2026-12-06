# Phase 1 close-out probes — verbatim transcription (R-013, R-016, R-011)

> Transcription-only document. All numbers below were already collected by the
> predecessor probe-p2 agent; this document transcribes them verbatim and does
> **not** re-run the probe scripts. No numbers are invented here.
>
> | Item | Detail |
> |---|---|
> | Test scale (R-013 / R-016) | 2 s @ 16 kHz, seeds 0–2, 6 synthetic stems per seed. Fixture artifacts verified present in this session at `/tmp/probe_r013/s0| s1| s2/` (each: `bass.wav`, `bvox.wav`, `drums.wav`, `guitar-lead.wav`, `keys.wav`, `pad.wav`, `labels.json`, `manifest.json`; 32000 frames @ 16000 Hz, mono, 2.0 s). |
> | Caveat (R-013 / R-016) | **Synthetic-only.** Real free-licence songs were **NOT** measured. Nothing here is evidence about real-song separation or descriptor quality. |
> | Scope (R-011) | Offline / no-network only. `urllib.request.urlopen` is monkeypatched with a fake opener (see `tests/test_acquire.py` header, lines 1–6); payload is 36-byte fixture bytes in `tmp_path`. No real download was performed. |
> | Commands — R-013/R-016 | Probe-p2's own scripts (numpy-only, runs kept in `/tmp`); not re-run for this transcription. The one command this document ran newly is the single tiny R-011 command in §3. |
> | Commands — R-011 | `python3 -m pytest tests/test_acquire.py -q` (tiny scale, verbatim result in §3). |

---

## 1. R-013 — `separate_mixture` vs mixture baseline (best-permutation SI-SDR, dB)

Method, as given: 2 s @ 16 kHz, seeds 0–2, 6 stems, best-permutation SI-SDR per
estimate vs the mixture baseline (i.e. baseline = SI-SDR of the unseparated
mixture against the true stem). "Wins" = estimate's best-permutation SI-SDR
beats the baseline for that stem.

### 1.1 Per-seed headline (verbatim)

| Seed | Mean separated SI-SDR (dB) | Mean mixture baseline (dB) | Wins |
|---|---|---|---|
| 0 | -5.468 | -7.893 | 5/6 |
| 1 | -4.855 | -8.984 | 5/6 |
| 2 | -3.994 | -8.608 | 4/6 |

### 1.2 Per-stem examples, seed 0 (verbatim)

| Estimate → true stem | Separated SI-SDR (dB) | Baseline (dB) | Outcome |
|---|---|---|---|
| est0 → bass | 4.706 | -5.434 | beats (a win) |
| est5 → drums | -21.415 | -16.223 | loses |

No other per-stem values were supplied for transcription; none are stated here.

### 1.3 Reading (factual, from the numbers above)

- Separation beat the mixture baseline for a majority of stems in every seed
  (5/6, 5/6, 4/6), and the mean separated SI-SDR was less negative than the
  mean baseline in every seed.
- It did **not** beat the baseline for every stem: seed 0 est5 → drums scored
  -21.415 dB against a -16.223 dB baseline (a loss of 5.192 dB for that stem),
  and each seed had at least one losing stem (5/6, 5/6, 4/6 wins).
- All of the above is on synthetic 2 s @ 16 kHz fixtures only (seeds 0–2).
  No real-song measurement exists in this probe set.

## 2. R-016 — `reference_descriptors` on `/tmp/probe_r013/s0/drums.wav`

Input: `reference_descriptors("/tmp/probe_r013/s0/drums.wav")` (the seed-0
synthetic drums stem, 2 s @ 16 kHz, mono). Verbatim descriptor values:

| Field | Value |
|---|---|
| `crest_db` | 20.504796 |
| `dynamic_range_db` | 185.704031 |
| `loudness_lufs` | -24.971548 |
| `spectral_centroid_hz` | 2411.00607 |
| `stereo_width` | 0.0 |

Determinism (verbatim): two calls returned `equal=True`, and byte-identical
JSON was `True`.

Caveat (verbatim scope): synthetic-only input (seed-0 drums fixture).
`stereo_width = 0.0` is consistent with the mono fixture (1 channel,
verified above); no stereo or real-song descriptor behaviour was measured.

## 3. R-011 — resume / size-cap behaviour (`tests/test_acquire.py` lines 130–207)

Transcribed from `tests/test_acquire.py` (line numbers as in the file).

### 3.1 Size-cap abort (section b, lines 152–172)

- `test_b_size_cap_content_length` (lines 153–159): fake opener advertises
  `Content-Length: 10**6` while the run is capped with
  `max_bytes_per_file=16`. Asserts: return code `rc == 1`; no destination
  file `test-item-01-*.wav` in cache; no `*.part` file remains
  ("partial must be removed").
- `test_b_size_cap_mid_stream_no_content_length` (lines 162–172): fake
  response carries **no** `Content-Length` header; same cap
  `max_bytes_per_file=16`. Asserts: `rc == 1`; no destination file; no
  `*.part` file. I.e. the cap is enforced mid-stream, not only from the
  header.

### 3.2 Resume / skip-if-verified (section d, lines 185–207)

- `test_d_skip_if_verified_no_redownload` (lines 186–192): first run returns
  `rc == 0` after exactly 1 opener call; a second identical run returns
  `rc == 0` and the opener call count stays at 1 — the already-verified
  file is skipped, with no re-download.
- `test_d_resume_from_part` (lines 195–207): simulates an interrupted
  download — the cache is pre-seeded with
  `test-item-01-fixture.wav.part` holding the first 10 bytes of the payload;
  the fake opener honours `Range` (206 + remainder). Asserts: `rc == 0`; the
  destination file's bytes equal the full payload; the first request's
  `Range` header is `bytes=10-` (i.e. `bytes={len(half)}-` with
  `len(half) == 10`).

### 3.3 Verbatim result of the one newly-run command (tiny scale)

Command: `python3 -m pytest tests/test_acquire.py -q`

```
....................                                                     [100%]
20 passed in 0.07s
```

Exit code 0. All 20 tests in the file passed, including the size-cap tests
(§3.1) and the resume/skip tests (§3.2). This is a mocked-network, tiny-fixture
run (few dozen bytes per fixture, `tmp_path` cache, `--delay 0 --retries 1
--timeout 5` via `run_main`); it involves no real network access and no real
dataset, and says nothing about live download behaviour.

---

## Scope and limits of this document

- Transcription only, per instructions: probe scripts were not re-run; the
  sole command executed for this document is the tiny R-011 pytest run above
  (exit 0, 20 passed in 0.07s), plus read-only existence checks of
  `/tmp/probe_r013/s0| s1| s2/` and of the fixture WAV headers.
- R-013/R-016: synthetic-only (2 s @ 16 kHz, seeds 0–2, 6 stems). Real
  free-licence songs were NOT measured; no claim about real-song separation
  quality or descriptor quality is made.
- R-011: offline/no-network scope only (monkeypatched `urlopen`, fake opener,
  byte-scale fixtures). No live-network or real-dataset behaviour was tested.
- No numbers beyond those listed in the tasking and the pytest output above
  are stated in this document.
