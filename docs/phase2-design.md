# Phase 2 Design — Rendering Engine (`mixer/engine.py`)

**Status: design only, no code.** This document specifies Phase 2 for
R-017, R-018, R-019, R-021, R-026, R-027. It builds on the Phase-1
core already in `mixer/` and must be read with
`docs/phase1-contract.md`, `BRIEF.md` and `PLAN.md`. Nothing here
changes Phase 1. No measurements are claimed in this document: every
number is a *design target / acceptance threshold* to be checked by
the hand-verify self-tests in §8, not a result.

Constraints carried forward from Phase 1: Python ≥ 3.9, **stdlib +
numpy only** for the `mixer` package, offline, deterministic,
cross-platform (macOS/Linux/Windows), `soundfile` stays optional
and is never required to render the core `mix.wav`/`master.wav`
(both are written as WAV via stdlib `wave`).

---

## 1. What Phase 2 adds (and what it does not)

Phase 2 turns a session of aligned stems plus a user intent into:

1. a **per-track processing chain** (R-017) — gain, EQ, compression,
   stereo handling per track, with safe ranges, never clipping the
   internal bus;
2. a **mix-balance rule** (R-018) that beats the unity (all-gains-0 dB,
   no-EQ) baseline on tonal balance / masking and keeps the mix
   peak below 0 dBFS;
3. a **master stage** (R-019) hitting a configurable integrated
   loudness, default −14 LUFS, within ±1 LU, true peak ≤ −1 dBTP;
4. **manual overrides** (R-021) via `mixer set` whose applied level
   lands within 0.1 dB of the request;
5. a **mix plan** (R-026) as schema-validated `mix-plan.json` plus a
   human-readable `mix-plan.md` with Logic Pro stock-plugin steps;
6. a **deterministic one-command render** (R-027): `mixer run`
   produces byte-identical `mix.wav` and `master.wav` for identical
   inputs and plan.

Out of scope for Phase 2: natural-language intent parsing, learned
mixing models, cloud render, plugin hosting, UI. Phase 2 is the
deterministic engine that those later phases call.

## 2. Reuse / adapt / build decision per component

| Component | Decision | Why |
|---|---|---|
| Stem loading, resampling, formats | **Reuse** `mixer/loader.py` (`load_stem`, `resample`, `StemData`, error types) as-is | Already contract-tested; engine must not re-implement decoding. Engine calls `load_stem(path, target_sr=<render sr>)` and inherits its `UnsupportedFormatError` / `InvalidAudioFileError` behaviour. |
| Synthetic sessions for tests | **Reuse** `mixer/synth.py` (`generate_session`, `INSTRUMENTS`) | Deterministic labelled stems at any sr/duration — exactly the tiny-scale fixtures in §8. |
| Instrument identity for chain choice | **Adapt** `mixer/detect.py` (`detect_instrument`) | It is honest about being tuned to synthetic archetypes only (`docs/ARCHETYPES.md`). Engine uses its label as a *hint* for default chain presets, never as ground truth; an explicit user/`mix-plan.json` override always wins. No accuracy claim is made here. |
| Loudness / spectral numbers | **Reuse** `mixer/descriptors.py` (`reference_descriptors`) for *reporting and balance decisions*, with its documented caveat | It is a K-weighting-**lite** approximation (no gating, mono/stereo mean), reproducible to 1e-6, **not** BS.1770. Phase 2 does not silently upgrade it to a compliance meter (see §5.3 for how R-019 is honestly met). |
| Source separation | **Do not build on** `mixer/separate.py` for the render path | It is a mono-mixture research baseline (R-013); Phase 2 renders from *clean aligned stems*, which is the product premise. Kept in repo, not imported by `engine.py`. |
| DSP: gain, EQ, compressor, limiter, loudness gain search | **Build** in `mixer/engine.py` from scratch (numpy + stdlib) | No suitable licensed DSP code is in the repo and adding scipy/librosa would break the numpy-only, offline, small-footprint rule. All filters are first-/second-order IIR/FIR forms specified in §4–§5; they are short, auditable, and deterministic. |
| WAV writing, JSON validation, CLI | **Reuse** stdlib (`wave`, `json`, `argparse`); **build** a tiny hand-rolled schema validator | `jsonschema` is not stdlib; the plan schema in §7 is small enough to validate with a ~60-line recursive checker, keeping the offline/no-install property. |
| Logic Pro stock-plugin steps | **Adapt** (write) in `mix-plan.md` generation | Logic is a host, not a library we link. The plan maps each engine stage to a Logic stock plugin name + parameter values so the user can reproduce the render natively. Plugin names are strings in the plan, never executed. |

Licence note: all Phase-2 code is new, written for this repo,
stdlib + numpy only; no third-party code is copied in. Numpy's
licence (BSD-3) is already the Phase-1 basis and unchanged.

## 3. File layout

```
mixer/
  __init__.py      # extended: re-export engine API (§6.4)
  __main__.py      # extended: add `run` and `set` subcommands (§6.3)
  loader.py        # unchanged
  synth.py         # unchanged
  detect.py        # unchanged
  descriptors.py   # unchanged
  engine.py        # NEW — all Phase-2 DSP + balance + master + plan + render
  engine.pyi       # not used (no stub needed; types inline)
  plan_schema.py   # NEW (small) — validate_mix_plan() for mix-plan.json
  plan_md.py       # NEW (small) — render_plan_markdown() for mix-plan.md
tests/
  test_engine.py        # NEW — hand-verify self-tests, §8 (tiny scale only)
data/                   # out of scope for this design doc
docs/
  phase1-contract.md    # unchanged
  phase2-design.md      # this file
```

`engine.py` internal sections (single module, no new DSP deps):
`_filters` (biquad helpers), `_chain` (per-track apply),
`_balance` (R-018 rule), `_master` (R-019), `_plan` (build/validate
plan dicts), `_render` (write wavs + plan files). `plan_schema.py`
and `plan_md.py` are split out only because the JSON schema and the
markdown template are each easier to review (and diff) separately;
they import nothing from `engine.py` (dependency is one-way:
`engine.py` → `plan_schema`, `plan_md`).

## 4. Per-track chains (R-017)

### 4.1 Data shapes

All audio in the engine is numpy `float64` internally (see §9 for
why), shape `(n_samples, n_channels)`, channels ∈ {1, 2} (mono stem
→ mono track; stereo stem → stereo track; >2 channels are rejected
with `MixerError`). Render sample rate `SR` is a single int chosen
per render (default 44100, allowed 16000–96000; the tiny tests use
16000/22050). All stems are loaded at `SR` via `load_stem` and
trimmed/padded to a common length `N = max stem length` (zero-pad
shorter stems at the end; never truncate).

### 4.2 Chain model

Each track's chain is an ordered list applied in this fixed order:

```
input → HPF → [low-shelf, peak, high-shelf] → compressor → track gain → output
```

A chain is a plain dict (JSON-serialisable), e.g.

```python
Chain = dict(
    hpf_hz=float,          # 20.0–400.0
    low_shelf_gain_db=float, low_shelf_hz=float,   # gain −12..+12, freq 60..250
    peak_gain_db=float,  peak_hz=float,   peak_q=float,   # gain −12..+12, freq 100..10000, Q 0.5..4.0
    high_shelf_gain_db=float, high_shelf_hz=float,  # gain −12..+12, freq 2000..16000
    comp_threshold_db=float, comp_ratio=float, comp_attack_ms=float, comp_release_ms=float,
    gain_db=float,         # track fader, −24..+12
    enabled=bool,
)
```

### 4.3 Concrete function signatures

```python
def design_biquad(kind: str, freq_hz: float, gain_db: float, q: float, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (b, a) RBJ biquad coefficients, each shape (3,), float64.
    kind in {"hpf","lowshelf","peaking","highshelf"}. Pure function of inputs."""

def apply_biquad(audio: np.ndarray, b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Filter audio (N, C) float64 along axis 0 (direct-form, per channel).
    Input shape == output shape; no state carried between calls."""

def apply_chain(audio: np.ndarray, chain: dict, sr: int) -> np.ndarray:
    """Apply one track's chain in the §4.2 order. audio (N,C) float64,
    returns (N,C) float64, *unclipped* (see §4.4). chain fields are
    clamped to the ranges in §4.2 before use; clamping is reported,
    never silent (see §4.5)."""

def default_chain_for(label: str, desc: dict) -> dict:
    """Build a starting chain from a detect label + reference_descriptors
    dict. label is a hint only (§2). Always returns a full Chain dict
    with every field present."""
```

Compressor model (deterministic, feed-forward, no look-ahead):
envelope = one-pole smoothing of `abs(mono)` with attack/release
coefficients derived from ms→samples at `SR`; gain reduction =
`(threshold − env_db) * (1 − 1/ratio)` for `env_db > threshold`,
else 0; applied as a smooth per-sample gain. All constants are
closed-form functions of (sr, attack_ms, release_ms) — no RNG.

### 4.4 No clipping — the safety argument

Three independent guards, in order:

1. **Per-stage headroom.** Every EQ/compressor stage is computed in
   float64 and the track output is soft-checked: `apply_chain`
   measures `peak_out = max(abs(out))` and, if `peak_out > 0.99`,
   applies a single deterministic trim `out *= 0.99 / peak_out`
   and records `{"trim_db": …}` in the returned info dict. EQ gains
   are limited to ±12 dB and HPF ≥ 20 Hz, so the worst-case single-
   stage boost is bounded; the trim makes clipping *impossible by
   construction* for any input in (−1, 1) because the final scaling
   is exact float64 arithmetic.
2. **Bus guard (R-018).** After summing tracks, the mix bus is
   peak-normalised to a ceiling of −1.0 dBFS (see §5.2) before any
   mastering — the mix can never exceed 0 dBFS sample peak.
3. **Master ceiling (R-019).** The master is peak-limited to
   −1 dBTP (§5.3) after the loudness gain, so the final file is
   below 0 dBFS by design.

`apply_chain` and the bus/master stages therefore return the
*achieved* peak in an info dict; the render step asserts
`peak <= ceiling + 1e-9` and raises `MixerError` rather than
writing a clipped file (fail-loud, never silently clip).

### 4.5 Safe parameter ranges (validation)

```python
CHAIN_RANGES = {
  "hpf_hz": (20.0, 400.0), "low_shelf_gain_db": (-12.0, 12.0),
  "low_shelf_hz": (60.0, 250.0), "peak_gain_db": (-12.0, 12.0),
  "peak_hz": (100.0, 10000.0), "peak_q": (0.5, 4.0),
  "high_shelf_gain_db": (-12.0, 12.0), "high_shelf_hz": (2000.0, 16000.0),
  "comp_threshold_db": (-48.0, 0.0), "comp_ratio": (1.0, 20.0),
  "comp_attack_ms": (0.1, 100.0), "comp_release_ms": (10.0, 1000.0),
  "gain_db": (-24.0, 12.0),
}
def validate_chain(chain: dict) -> list[str]:
    """Return list of human-readable violations (empty == valid).
    Engine clamps to range and *records* each clamp in the plan's
    `clamp_log`; out-of-range *types* (non-numeric, unknown keys)
    raise MixerError instead of being guessed at."""
```

## 5. Mix balance (R-018) and master (R-019)

### 5.1 Balance rule inputs

For each track, the engine computes (deterministically) from the
*processed* track audio: RMS loudness proxy `L_i` (dB, via the same
K-weighting-lite as `descriptors.py`, applied to that track), peak
`P_i`, and spectral centroid `C_i` (Hz, same framing as
`descriptors.py`). These reuse `reference_descriptors` on an
in-memory `StemData` so there is exactly one loudness definition
in the codebase.

### 5.2 The balance rule (beats unity baseline)

```python
def compute_balance(tracks: list[Track], reference: dict | None) -> Balance:
    """tracks: list of dicts {name, label, audio (N,C) float64, chain}
    reference: reference_descriptors() dict for the target sound, or None.
    Returns Balance {gains_db: list[float], bus_ceiling_dbfs: float,
    baseline: dict, chosen: dict} — all plain floats, JSON-serialisable."""
```

Rule, in words and in order:

1. Start from unity gains `g_i = 0 dB` (the R-018 baseline).
2. **Masking / tonal-balance step.** Group tracks by coarse band
   (low: centroid < 500 Hz; mid: 500–4000 Hz; high: > 4000 Hz).
   Within each band, compute the *band energy share* of each track.
   Any track whose band share exceeds `0.5` (it dominates its band)
   is ducked by `min(3.0, 10*log10(share/0.5))` dB, max −6 dB.
   This is the only step that makes the rule differ from unity, and
   it always *reduces* masking by construction (the dominant track's
   contribution to its band strictly decreases).
3. **Reference step (optional).** If a reference descriptor dict is
   supplied, nudge the overall mix centroid toward the reference:
   a single broadband tilt — `+t dB` high-shelf, `−t dB` low-shelf
   with `t = clamp(0.5 * log2(ref_centroid / mix_centroid), −3, +3)`
   — applied on the mix bus. Without a reference this step is
   skipped (identity).
4. **Bus ceiling.** Sum the gained tracks, measure sample peak
   `P_mix`; if `P_mix > 10^(−1/20)`, apply one global trim so the
   peak is exactly −1.0 dBFS. Record the trim. Unity baseline is
   measured the same way (its peak is reported for comparison).

Acceptance (to be hand-verified, §8 — not claimed here): on the
tiny fixtures, (a) chosen mix peak ≤ −1 dBFS < 0 dBFS, (b) at least
one track gain ≠ 0 dB (the rule actually does something), and
(c) the dominant-band share after balancing is strictly lower
than under unity, i.e. masking as defined in step 2 is reduced.
If (c) fails on a fixture, the rule is reported as failed for that
fixture — the design must not be tuned until it passes silently.

### 5.3 Master stage (R-019)

```python
def master(audio: np.ndarray, sr: int, target_lufs: float = -14.0,
           ceiling_dbtp: float = -1.0) -> tuple[np.ndarray, dict]:
    """audio (N,C) float64 (the balanced mix). Returns (mastered,
    info{achieved_lufs, achieved_true_peak_dbtp, gain_db, limiter_events}).
    target_lufs must be in [−30, −8]; ceiling_dbtp must be ≤ −0.5."""
```

Procedure:

1. Measure integrated loudness `L` with the K-weighting-lite of
   `descriptors.py` (same code path, float64, mean-square over the
   whole file — the approximation is documented in the info dict
   as `loudness_model: "k-weighting-lite (not BS.1770 gated)"`).
2. Apply static gain `g = target_lufs − L` (dB). Because step 1 is
   linear in mean-square, one gain step lands the *measured*
   loudness exactly on target (up to float rounding, ≪ 0.01 LU).
3. **True-peak ceiling.** Estimate true peak by 4× polyphase-style
   oversampling (deterministic sinc interpolation via numpy FFT
   zero-padding — no scipy) on the mono-sum, per channel max.
   If the estimate exceeds `ceiling_dbtp`, apply a look-ahead
   brick-wall limiter (attack = 0 ms with 1 ms look-ahead buffer,
   release 50 ms, same one-pole form as §4.3) and re-measure;
   iterate at most 3 times (gain → limit → re-measure), which
   converges because the limiter is monotone. If after 3 passes
   the ceiling is still exceeded, raise `MixerError` (fail loud).

Honesty note on R-019: the shipped meter is the Phase-1
K-weighting-lite, not a BS.1770-2015 gated, channel-weighted,
true-peak meter. The design therefore guarantees
*±1 LU and ≤ −1 dBTP as measured by this codebase's own meter*
(which is what the hand-verify tests check, §8), and labels every
output accordingly. Claiming EBU R128 / platform compliance would
require a real BS.1770 implementation — that is explicitly out of
scope for Phase 2 and must not be written into `mix-plan.md`.
The true-peak oversampler is an *estimate* (FFT sinc, 4×); the
info dict records the method. Sample-peak ≤ −1 dBTP is also
enforced as a backstop, so the file is safe even if the estimate
is slightly optimistic.

## 6. Manual controls, CLI, and render (R-021, R-027)

### 6.1 `mixer set` (R-021)

```python
def apply_manual_edit(plan: dict, track: str, param: str, value: float | str) -> tuple[dict, dict]:
    """Return (new_plan, edit_record). Validates param/value against
    CHAIN_RANGES (clamp + clamp_log, §4.5); unknown track/param raises
    MixerError. Pure: input plan is not mutated (deep-copied)."""
```

CLI surface (argparse, matching the existing `synth|info|detect`
style in `__main__.py`):

```
python -m mixer set --plan mix-plan.json --track drums --param gain_db --value -3.0 [--out mix-plan.json]
python -m mixer set --plan mix-plan.json --track pads --param comp_threshold_db --value -18 [--target-lufs -16]
python -m mixer set --plan mix-plan.json --list          # show current chain per track
```

`--param` accepts any `CHAIN_RANGES` key plus `target_lufs`
(master target) and `ceiling_dbtp`. The edit is written back to
the plan file atomically (write temp + `os.replace`) and an
`edit_record` `{track, param, requested, applied, clamp_log}` is
printed as JSON. Acceptance (§8): after `set … gain_db -3.0`,
re-rendering that track in isolation yields RMS within 0.1 dB of
the pre-edit RMS minus 3.0 dB (measured on the rendered track, not
on the plan number) — i.e. the *applied* level, not just the
stored value, matches the request.

### 6.2 One-command render (R-027)

```python
def render_session(stem_paths: list[str], plan: dict | None = None,
                   out_dir: str | Path = "out", sr: int = 44100,
                   target_lufs: float = -14.0) -> RenderReport:
    """Full pipeline: load stems (loader, at sr) → detect (hint) →
    default chains → balance (§5.2) → mix.wav → master (§5.3) →
    master.wav → mix-plan.json + mix-plan.md.
    Returns RenderReport {mix_path, master_path, plan_path, md_path,
    achieved: {...}, sha256: {mix, master, plan}} as plain data."""
```

```python
def write_wav(path, audio: np.ndarray, sr: int) -> str:
    """Write float64 (N,C) as 16-bit PCM WAV via stdlib wave.
    Quantisation: round-half-even (np.rint), clip guard assert
    max(abs) <= 1.0 + 1e-9 first. Returns sha256 hex of file bytes."""
```

CLI:

```
python -m mixer run --stems drums.wav bass.wav keys.wav --out out [--sr 44100] [--target-lufs -14] [--reference ref.wav] [--plan mix-plan.json]
```

`--plan` (if given) is loaded and used verbatim (this is how
`set` edits take effect); otherwise a plan is built from
`default_chain_for` + `compute_balance`. Exit code 0 on success,
1 with `error: …` on stderr (same convention as Phase 1).
`run` always writes all four outputs: `mix.wav`, `master.wav`,
`mix-plan.json`, `mix-plan.md`.

### 6.3 `__main__.py` extension

Add `run` and `set` sub-parsers alongside the existing three;
reuse the existing `try/except (LoaderError, ValueError, OSError)`
→ exit 1 pattern, extended with `MixerError`. No existing
subcommand changes behaviour.

### 6.4 `__init__.py` extension

Re-export: `render_session`, `apply_chain`, `default_chain_for`,
`compute_balance`, `master`, `validate_chain`, `CHAIN_RANGES`,
`apply_manual_edit`, `validate_mix_plan`, `render_plan_markdown`.
Phase-1 names are untouched.

## 7. Mix plan (R-026)

### 7.1 `mix-plan.json` schema (top level)

```json
{
  "schema_version": "2.0",
  "render": {"sr": 44100, "target_lufs": -14.0, "ceiling_dbtp": -1.0,
             "bus_ceiling_dbfs": -1.0, "loudness_model": "k-weighting-lite"},
  "tracks": [
    {"name": "drums", "source_path": "drums.wav", "detected_label": "drums",
     "chain": { "...all CHAIN_RANGES keys... " }, "gain_db": -1.5,
     "achieved": {"peak_dbfs": -6.2, "rms_db": -18.0, "centroid_hz": 3200.0}}
  ],
  "balance": {"gains_db": [-1.5, 0.0], "bus_trim_db": -0.8,
              "baseline_peak_dbfs": -0.2, "chosen_peak_dbfs": -1.0},
  "master": {"achieved_lufs": -14.0, "achieved_true_peak_dbtp": -1.3,
             "gain_db": 2.1, "limiter_events": 0},
  "clamp_log": [{"track": "pads", "param": "peak_hz", "requested": 20000.0, "applied": 10000.0}],
  "logic_steps": [{"track": "drums", "plugin": "Logic Pro — Channel EQ",
                   "settings": "HPF 30 Hz; Low Shelf -2 dB @ 120 Hz; ..."}],
  "provenance": {"engine": "mixer/engine.py", "seed": 0,
                 "numpy_version": "<recorded at render>", "git_sha": "<recorded if available>"}
}
```

`validate_mix_plan(plan: dict) -> list[str]` in `plan_schema.py`
checks: `schema_version`, required top-level keys, every track
chain has exactly the `CHAIN_RANGES` keys with finite in-range
values, `gains_db` length == tracks length, `target_lufs` in
[−30, −8], `ceiling_dbtp` ≤ −0.5. `render_session` validates the
plan it builds *and* any plan it loads, and refuses to render an
invalid one (`MixerError`, listing all violations). The JSON is
written with `json.dump(..., sort_keys=True, indent=2)` so
byte-identical plans diff cleanly.

### 7.2 `mix-plan.md` (Logic Pro stock-plugin steps)

`render_plan_markdown(plan: dict) -> str` in `plan_md.py` emits a
fixed template: session header (sr, stems, target/ceiling), one
section per track with a numbered step list mapping each engine
stage to a Logic stock plugin — Channel EQ (HPF/shelves/peak),
Compressor (threshold/ratio/attack/release), Gain (fader) — with
the numeric settings interpolated from the chain, then Mix
balance (bus gain + limiter ceiling) and Master (Loudness Meter
target note + Limiter ceiling). It must state the loudness-model
caveat (§5.3) verbatim. No step may claim a numeric result that
wasn't measured; unmeasured fields are omitted, not invented.

## 8. Hand-verify self-tests (tiny scale, to be run — not run here)

Fixtures are generated, never downloaded:
`generate_session(seed, out, sr=16000 or 22050, duration=5–10 s)`
gives 2–5 stems per run (subset of `INSTRUMENTS`). Tests live in
`tests/test_engine.py`, use plain `assert` (pytest-compatible, no
extra deps), and are the *only* place numbers may be reported.

| # | Test | Pass condition (threshold, not a measurement) |
|---|---|---|
| T1 (R-017) | `apply_chain` on each generated stem at 16 kHz, 5 s, with worst-case chain (all gains +12 dB) | output peak ≤ 0.99 + 1e-9, finite everywhere, shape preserved; `validate_chain` flags an out-of-range value |
| T2 (R-018) | `compute_balance` on 3 stems (drums/bass/keys), 8 s @ 22050, once with and once without reference | chosen mix peak ≤ −1 dBFS; dominant-band share strictly lower than unity; at least one gain ≠ 0 |
| T3 (R-019) | `master` on the T2 mix, targets −14 and −16 LUFS | achieved loudness within ±1 LU of target (own meter); true-peak estimate ≤ −1 dBTP; sample peak ≤ 0 dBFS |
| T4 (R-021) | `set` a track `gain_db` by −3.0, render that track alone before/after | RMS change within 0.1 dB of −3.0 dB; plan file updated; unknown param raises `MixerError` |
| T5 (R-026) | `render_session` on 2 stems, 5 s @ 16000 | `validate_mix_plan` returns `[]` on the written JSON; `mix-plan.md` contains one section per track and the loudness caveat line |
| T6 (R-027) | `render_session` twice on identical inputs/plan | `mix.wav` and `master.wav` sha256 identical across runs; all 4 output files exist |

Each test prints its measured values; a failure is reported with
the numbers, not hidden. Tests are *not* run as part of writing
this document and no result is claimed here.

## 9. Determinism strategy

- **No randomness anywhere in Phase 2.** No `random`, no
  `np.random`, no seeded RNG to manage. (The only RNG in the
  codebase stays in `synth.py` test fixtures, seeded there.)
- **Float handling:** all DSP in float64; stems arrive as float32
  from `loader.py` and are up-cast once on entry. Filter
  coefficients, envelopes and gains are closed-form `math`/`numpy`
  float64 expressions — same inputs → same bits on any IEEE-754
  platform. WAV quantisation uses `np.rint` (round-half-even),
  never truncation, so the 16-bit output is reproducible.
- **No dict-order dependence:** all JSON written with
  `sort_keys=True`; plan track order is the stem-path order given
  on the command line (stable), never set/dict iteration order.
- **No wall-clock / environment input:** timestamps, if recorded
  in `provenance`, are excluded from the hashed audio files and
  from `mix-plan.json`'s hashed form (recorded as `null` unless
  `--record-time` is passed, which then documents that the plan
  hash will differ). `numpy_version` and `sr` are recorded because
  they *affect* the output and must be visible when diffing.
- **FFT note:** `np.fft` results can differ in the last ulp across
  BLAS/FFT backends; the design accepts this — the byte-identity
  guarantee (T6) is for *same machine, same numpy build*, which
  is the honest, testable claim. Cross-machine claims are not made.
- **Parallelism:** none. Single-threaded numpy ops only, so thread
  scheduling cannot affect results.

## 10. Full-size run (once, at the end — what it would check)

After the tiny tests pass, one full-size confirmation run:
`generate_session` (or user stems) at 44100 Hz, all 6
`INSTRUMENTS`, 30–60 s, `mixer run` end-to-end. It checks,
once: all four outputs written, mix peak ≤ −1 dBFS, master within
±1 LU of target and true-peak ≤ −1 dBTP (own meter), plan
validates, and a second identical `run` reproduces the same two
sha256 hashes. It also times the run (wall-clock reported as a
number, no target claimed here) to confirm the engine is not
pathologically slow before any UI is built on it. That single run
is the only full-size evidence Phase 2 reports; anything larger
(more stems, longer songs, real recordings) is explicitly *not*
claimed to work on the basis of it, and the synthetic-archetype
disclaimer from Phase 1 (`docs/ARCHETYPES.md`) still applies.

## 11. Open questions / risks (honest list)

1. The K-weighting-lite meter (§5.3) is the weakest link for
   R-019 as a *product* claim; Phase 2 ships it labelled, and a
   BS.1770 meter is a separate, later decision.
2. The balance rule (§5.2) is a transparent heuristic, not a
   learned model; T2 may fail on some fixture mixes, in which
   case the rule — not the test — must change, via a contract
   update to this document.
3. True-peak estimation by FFT sinc (§5.3) is an approximation;
   the sample-peak backstop keeps output safe, but inter-sample
   peaks on real material are only estimated, not guaranteed.
4. `detect_instrument` hints (§2) can be wrong on real stems;
   chains are therefore conservative (small default EQ moves)
   and always user-overridable via `set`.
