# Phase-1 Contract — multitrack-ai-mixer (`mixer`)

Status: **implemented contract**. Code must implement exactly the APIs, schemas,
error types and file layouts below. Any change requires updating this file first.
Phase 1 covers R-012, R-014, R-015, R-016 and the packaging part of R-030.

Dependencies: Python ≥ 3.9, **stdlib + numpy only** for the `mixer` package.
`soundfile` is *optional* (only for FLAC/MP3 decoding); it must not be required
at import time. No network access anywhere in this package.

Test scale for phase 1: 8.0 s stems @ 22050 Hz, 30 labelled sessions
(seeds 0–29) for synth/detect tests, 180 stems total.

---

## 1. Package layout

```
mixer/
  __init__.py      # exports StemData, errors, and the public functions below
  __main__.py      # CLI: main(argv=None) -> int
  loader.py        # StemData, load_stem, errors
  synth.py         # generate_session, INSTRUMENTS
  detect.py        # detect_instrument
  descriptors.py   # reference_descriptors
pyproject.toml     # name "mixer", python>=3.9, deps: numpy only
tools/ci_smoke.sh  # CLI + pytest + manifest_gate smoke
tools/manifest_gate.py  # reused unchanged from phase 0 (data manifest gate)
docs/ARCHETYPES.md # synth archetypes + non-generalisation disclaimer
tests/
  test_loader.py  test_synth.py  test_detect.py  test_descriptors.py
```

Public imports (from `mixer`): `StemData`, `load_stem`, `generate_session`,
`detect_instrument`, `reference_descriptors`, `MixerError`,
`UnsupportedFormatError`, `InvalidAudioFileError`, `INSTRUMENTS`.

---

## 2. Stem metadata schema (`StemData`)

`mixer.loader.StemData` is a dataclass, immutable by convention:

| Field | Type | Invariant |
|---|---|---|
| `audio` | `numpy.ndarray`, dtype `float32`, shape `(n_samples, channels)` | `n_samples >= 1`, `channels in (1, 2)`, all values finite, nominally in `[-1.0, 1.0]` (decoding clips int input to that range). Mono is always 2-D with `channels == 1` — never a 1-D array from `load_stem`. |
| `sample_rate` | `int` | `> 0`. After loading, this is the (possibly resampled) target rate. |
| `channels` | `int` | `== audio.shape[1]`, in `(1, 2)`. |
| `duration` | `float` (property) | `== audio.shape[0] / sample_rate`, seconds, `> 0`. |
| `source_path` | `str` | The path as passed to `load_stem` (stringified). |
| `provenance` | `dict[str, Any]` | See below. JSON-serialisable (str/int/float/bool only). |

`provenance` keys (all always present, no extras required by consumers):

```json
{
  "format": "wav | aiff | flac | mp3",
  "decoder": "wave | aifc | soundfile",
  "original_sample_rate": 44100,
  "original_channels": 2,
  "target_sample_rate": 22050,
  "sample_width_bytes": 2,
  "resampled": true
}
```

`load_stem(path, target_sr=22050) -> StemData` — `target_sr` is an `int > 0`
or `None` (keep native rate). Resampling is linear interpolation
(`numpy.interp` per channel); if `target_sr == original_sample_rate`,
`resampled` is `false` and the audio is a copy of the decoded samples.

### Formats

| Extension (case-insensitive) | Decoder | Notes |
|---|---|---|
| `.wav` | stdlib `wave` | 8/16/24/32-bit PCM. |
| `.aif`, `.aiff` | stdlib `aifc` | 8/16/24/32-bit PCM. |
| `.flac`, `.mp3` | `soundfile` **if importable** | If `soundfile` is not installed, raise `UnsupportedFormatError` (see §5). Never try to decode these by hand. |

Format is chosen by extension; an unrecognised extension raises
`UnsupportedFormatError` naming the file. A file whose extension is recognised
but whose contents cannot be decoded raises `InvalidAudioFileError` naming
the file. *Every* loader error message contains the file path as passed in.

Integer PCM → float32 conversion: signed samples divided by `2**(8*width-1)`;
8-bit WAV/AIFF PCM is unsigned, so `(b - 128) / 128`.

---

## 3. Fixture / session manifest schema (synth output)

`generate_session(seed, out_dir, sr=22050, duration=8.0, instruments=None) -> dict`

- `seed`: `int`, required positional. `out_dir`: `str | Path`, created if needed.
- `sr`: `int > 0`, default `22050`. `duration`: `float > 0` seconds, default `8.0`.
- `instruments`: `list[str] | None`. `None` means all of `INSTRUMENTS`
  (see §6, `docs/ARCHETYPES.md`): `["drums", "bass", "keys", "pad",
  "guitar-lead", "bvox"]`. Unknown names raise `ValueError` naming the
  offending instrument. Order is preserved in the manifest.
- Returns the manifest `dict` **and** writes it, byte-deterministically
  (`json.dumps(..., sort_keys=True, indent=2)` + trailing newline), to
  `<out_dir>/manifest.json`. The same stem list is also written to
  `<out_dir>/labels.json` as `{"labels": [ {instrument, filename}, ... ]}`
  combined with session fields (see schema).
- Determinism: same `(seed, sr, duration, instruments)` ⇒ byte-identical
  WAV files and byte-identical JSON files. All randomness comes from
  `random.Random(seed)` (and `numpy` generators seeded from it); no wall
  clock, no global RNG, no `hash()`. WAVs are 16-bit PCM written with stdlib
  `wave` (its header contains no timestamps).

### `manifest.json` schema

```json
{
  "seed": 7,
  "sample_rate": 22050,
  "duration": 8.0,
  "tempo_bpm": 110.0,
  "key": "G",
  "instruments": ["drums", "bass"],
  "stems": [
    {"instrument": "drums", "filename": "drums.wav",
     "path": "drums.wav", "channels": 1, "sample_rate": 22050,
     "duration": 8.0, "peak": 0.8}
  ],
  "version": 1
}
```

Field rules:

| Field | Type | Rule |
|---|---|---|
| `seed` | int | echo of input |
| `sample_rate` | int | echo of `sr` |
| `duration` | float | echo of input |
| `tempo_bpm` | float | one of `90.0, 100.0, 110.0, 120.0`, chosen by the seeded RNG |
| `key` | str | one of `"C", "G", "D", "A", "F"`, chosen by the seeded RNG |
| `instruments` | list[str] | echo of resolved instrument list, order preserved |
| `stems[]` | list | one entry per instrument, same order as `instruments` |
| `stems[].instrument` | str | the label (ground truth for R-015 tests) |
| `stems[].filename` / `stems[].path` | str | basename of the WAV in `out_dir` (both keys present, same value) |
| `stems[].channels` | int | 1 or 2 (`pad` is stereo, the rest mono) |
| `stems[].sample_rate` | int | `== sample_rate` |
| `stems[].duration` | float | file duration in seconds |
| `stems[].peak` | float | peak absolute amplitude of the written PCM, in `[0, 1]` |
| `version` | int | `1` |

`labels.json` schema: `{"seed", "tempo_bpm", "key", "sample_rate",
"duration", "labels": [{"instrument", "filename", "path"}, ...]}` with the
same values as the manifest. Written with the same deterministic JSON rules.

Peak normalisation: each stem is peak-normalised to `0.8` (if its peak
exceeds `0`) before writing, so tests do not depend on absolute level.

---

## 4. Detector API

`detect_instrument(stem) -> tuple[str, float]`

- `stem`: a `StemData`, or a `str`/`Path` path to an audio file (loaded with
  `load_stem(..., target_sr=22050)`).
- Returns `(label, confidence)` where `label` is one of `INSTRUMENTS` and
  `confidence` is a `float` in `[0.0, 1.0]`, higher = more certain.
  The pair is returned as a plain `tuple` (not a dict, not a dataclass).
- Features (all computed from the loaded float32 audio): spectral centroid,
  zero-crossing rate, onset density (onsets/sec from spectral-flux peaks),
  RMS band-energy fractions (low `<250 Hz`, low-mid `250–2000 Hz`,
  presence `2–6 kHz`, high `>6 kHz`), crest factor.
- Decision: an ordered rule set scores each instrument and the highest
  scoring label wins; confidence is a monotonic function of the winning
  margin, clipped to `[0, 1]`. Deterministic: same input ⇒ same output.

> **Disclaimer (also in `mixer/detect.py` and `docs/ARCHETYPES.md`):**
> these rules are tuned to the *synthetic* archetypes in `mixer/synth.py`.
> They do **not** generalise to real recordings. Real-instrument accuracy
> requires the real licensed data of R-011 and a learned model; no claim
> about real-world accuracy is made or implied by the ≥85% figure, which
> is accuracy on labelled *synthetic* sessions only.

Gate: `tests/test_detect.py` generates 30 labelled sessions
(seeds 0–29, default settings) and requires accuracy `>= 0.85`
(≥153/180 stems) and every returned confidence in `[0, 1]`.

## 5. Descriptor API

`reference_descriptors(path) -> dict[str, float]`

- `path`: `str`/`Path` to an audio file. A `StemData` is also accepted
  (its `source_path` is used only for error messages).
- Returns a dict with **exactly** these keys, all Python `float`, all finite
  (never NaN/inf, even for silence — silence yields the documented floor
  values, not exceptions):

| Key | Unit | Definition |
|---|---|---|
| `loudness_lufs` | LUFS (approx.) | RMS-dB approx. with K-weighting-lite: `-0.691 + 10*log10(mean_square)` of the mono mix after a one-pole high-shelf-lite emphasis; mean square floored at `1e-12`. Labelled "approx." because no BS.1770 gating/K-filter is implemented. |
| `spectral_centroid_hz` | Hz | Magnitude-weighted mean frequency, Hann-windowed 2048-sample frames (hop 1024) averaged over the mono mix. |
| `crest_db` | dB | `20*log10(peak / rms)`, floored at `0.0`. |
| `stereo_width` | 0–1 | Mono ⇒ `0.0`. Stereo ⇒ `rms(L-R) / (rms(L) + rms(R))`, clipped to `[0, 1]` (dual-mono ⇒ 0). |
| `dynamic_range_db` | dB | 95th − 10th percentile of frame-RMS in dB (2048-sample frames, hop 1024), `>= 0.0`. |

Reproducibility: same file ⇒ same dict to within `1e-6` on re-run
(verified by `tests/test_descriptors.py`). Keys/values are numbers only —
no strings, no nested dicts.

## 6. Error types

All in `mixer.loader`, re-exported from `mixer`:

```python
class MixerError(Exception): ...                  # base for all mixer errors
class UnsupportedFormatError(MixerError): ...     # unknown ext, or FLAC/MP3 w/o soundfile
class InvalidAudioFileError(MixerError): ...      # missing/corrupt/undecodable file
```

- Every instance's message contains the offending file path string.
- `UnsupportedFormatError` for FLAC/MP3 without `soundfile` must name the
  file *and* mention `soundfile`.
- Library code never calls `sys.exit`; the CLI maps `MixerError` to exit
  code `2` with the message on stderr.
- `generate_session` raises `ValueError` (not `MixerError`) for an unknown
  instrument name or non-positive `sr`/`duration`, naming the bad value.

## 7. CLI

`python -m mixer <subcommand>` and the `mixer` console script
(`mixer.__main__:main`). `main(argv=None) -> int`, returns the exit code.

| Command | Output | Exit |
|---|---|---|
| `mixer synth --seed N --out DIR [--sr INT] [--duration FLOAT] [--instruments a,b,c]` | manifest JSON on stdout | 0 |
| `mixer info PATH` | one JSON object: `StemData` metadata (no audio) + `descriptors` dict | 0 |
| `mixer detect PATH` | one JSON object `{"path", "label", "confidence"}` | 0 |

`info` JSON keys: `source_path, sample_rate, channels, duration,
provenance, descriptors`. On `MixerError`: message to stderr, exit `2`.
On bad arguments: argparse default, exit `2`.

CLI selection of instruments for `synth`: comma-separated, default all.

## 8. Packaging (R-030, packaging part only)

- `pyproject.toml`: `[build-system] setuptools`, `name = "mixer"`,
  `requires-python = ">=3.9"`, `dependencies = ["numpy"]`,
  `[project.scripts] mixer = "mixer.__main__:main"`.
- `tools/ci_smoke.sh`: `set -euo pipefail`; runs `manifest_gate
  --validate-only`, `python -m mixer synth --seed 0 --out /tmp/...`,
  `info` + `detect` on a generated stem, then `python -m pytest -q`.
  Checksums are produced by hashing the generated fixture directory
  (`sha256sum` / `shasum -a 256`) and comparing two consecutive synth runs.
