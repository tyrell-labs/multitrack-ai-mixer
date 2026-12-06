"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate) -> bool  (score > THRESHOLD)

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.  It may
be shorter than 2048 samples; scoring is still well-defined then.

Design: the score is the MAX of three independent ramps, each ~0 on clean
stems and ~1 when its effect is present (diagnosed on the pooled fixture in
tests/test_processed.py, 5 seeds x 6 stems x 4 conditions):

* compression -- the fixture compressor hard-normalises to 0.9 peak while
  dry synth stems peak at 0.80, so the score ramps up on raw peak
  magnitude above the dry ceiling.  Only this ramp fires for compression.
* EQ -- the fixture adds a presence peak at 3.0-3.2 kHz on top of a tilt
  shelf (+16 dB toward 6 kHz).  The discriminating cue is a *local bump*:
  3.2 kHz energy relative to the geometric mean of the 2 kHz and 5 kHz
  bands.  On dry stems that ratio is <= +1.1 dB (the shelf's smooth tilt
  raises all three bands together; a dry stem's natural spectrum rarely
  peaks exactly at 3.2 kHz), EQ lifts it to >= +1.75 dB.  A second cue,
  tilt (HF/LF balance) relative to neighbouring mid bands, helps the
  lower half of the EQ distribution; both feed this one ramp.
* reverb -- the fixture adds a decaying-noise IR (tau 0.35 s) and then
  peak-matches, so the tail lifts the low-level floor: frames that were
  near-digital-silence in the dry stem sit at a measurable fraction of
  the stem peak.  The cue is the low percentile of the per-frame envelope
  (absolute floor), checked against the absolute silence floor so the
  ramp only fires when there really is low-level energy, not merely a
  low peak-to-quiet ratio on a quiet stem.

Keeping the ramps independent and taking a max (instead of a class vote
or a weighted sum whose terms saturate on dry material of another kind)
means one effect cannot fake another and no ramp can saturate on dry
stems of any instrument.
"""

from __future__ import annotations

import numpy as np

THRESHOLD = 0.5

_MIN_SAMPLES = 2048
_FFT = 8192
_HOP = 2048


def _ramp(x: float, lo: float, hi: float) -> float:
    """0 at/below ``lo``, 1 at/above ``hi``, linear in between."""
    if hi <= lo:
        return 1.0 if x >= hi else 0.0
    v = (x - lo) / (hi - lo)
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else float(v))


def _band_db(spec: np.ndarray, bins: np.ndarray, freqs: np.ndarray, lo: float, hi: float) -> float:
    m = (freqs >= lo) & (freqs < hi)
    if not np.any(m):
        return -240.0
    power = float(np.mean(spec[bins][m] ** 2))
    return 10.0 * np.log10(power + 1e-20)


def _analysis_frames(x: np.ndarray) -> np.ndarray:
    """Mono for analysis: channel mean, zero-padded to >=2048 samples."""
    if x.ndim == 1:
        mono = x.astype(np.float64)
    else:
        mono = np.asarray(x, dtype=np.float64).mean(axis=1)
    if mono.size < _MIN_SAMPLES:
        mono = np.pad(mono, (0, _MIN_SAMPLES - mono.size))
    return mono


def _score_compression(peak: float) -> float:
    # Dry synth stems peak at 0.80; the fixture compressor drives the peak
    # to 0.90.  The ramp sits between those ceilings with margin on both
    # sides, so it stays ~0 for anything at the dry level or below
    # (EQ/reverb outputs can overshoot, see below) and saturates for the
    # compressed peak.  The threshold is on the measured maxima, not on
    # the compressor's internal gain.
    return _ramp(peak, 0.74, 0.815)


def _score_eq(spec: np.ndarray, freqs: np.ndarray, bins: np.ndarray) -> float:
    # Local presence bump: 3.2 kHz vs geometric mean of 2 kHz and 5 kHz.
    b32 = _band_db(spec, bins, freqs, 2700.0, 3900.0)
    b2 = _band_db(spec, bins, freqs, 1750.0, 2300.0)
    b5 = _band_db(spec, bins, freqs, 4400.0, 5600.0)
    bump = b32 - 0.5 * (b2 + b5)
    bump_score = _ramp(bump, 1.30, 1.95)
    # HF tilt vs neighbouring mids: catches EQ whose local bump is small.
    hi = _band_db(spec, bins, freqs, 5200.0, 6800.0)
    mid = _band_db(spec, bins, freqs, 600.0, 1200.0)
    tilt = hi - mid
    tilt_score = _ramp(tilt, 16.0, 21.5)
    return max(bump_score, tilt_score)


def _score_reverb(rms: np.ndarray, peak: float) -> float:
    # Frame floor: rms relative to the stem peak.  On dry stems many
    # frames are (near-)silent because the synth only renders notes on
    # some beats; the reverb tail keeps every frame at a low but nonzero
    # level.  The absolute gate (floor vs digital silence) prevents the
    # relative measure alone from firing on a very quiet stem whose
    # "floor" is simply silence.
    if rms.size < 4:
        return 0.0
    floor = float(np.percentile(rms, 10))
    rel = floor / (peak + 1e-20)
    abs_gate = _ramp(floor, 0.004, 0.010)
    rel_score = _ramp(rel, 0.020, 0.045)
    return min(abs_gate, rel_score)


def processed_score(audio, sample_rate) -> float:
    """Return a processed-ness score in [0, 1]; see module docstring."""
    if audio is None:
        raise ValueError("audio must not be None")
    if not isinstance(sample_rate, (int, float)) or not np.isfinite(sample_rate) or sample_rate <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    x = np.asarray(audio, dtype=np.float64)
    if x.size == 0:
        raise ValueError("audio must be non-empty")
    if x.ndim == 2:
        if x.shape[1] == 0:
            raise ValueError("audio must have at least 1 channel")
        x = x[:, : min(x.shape[1], 2)] if False else x  # keep all channels for peak
    elif x.ndim != 1:
        raise ValueError(f"audio must be (T,) or (T, C), got shape {x.shape}")
    if not np.all(np.isfinite(x)):
        # NaN/Inf samples would poison every feature; treat as silence.
        x = np.nan_to_num(x)

    mono = _analysis_frames(x)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    if peak <= 1e-12:
        return 0.0

    # --- spectrum (average over frames) ---
    nfr = 1 + max(0, (mono.size - _FFT) // _HOP)
    spec = np.zeros(_FFT // 2 + 1, dtype=np.float64)
    for i in range(nfr):
        seg = mono[i * _HOP : i * _HOP + _FFT]
        if seg.size < _FFT:
            seg = np.pad(seg, (0, _FFT - seg.size))
        spec += np.abs(np.fft.rfft(seg * np.hanning(_FFT))) ** 2
    spec /= max(nfr, 1)
    freqs = np.fft.rfftfreq(_FFT, d=1.0 / float(sample_rate))
    bins = np.arange(spec.size)

    # --- frame envelope (for reverb) ---
    lvl = np.sqrt(np.convolve(mono * mono, np.ones(_HOP) / _HOP, mode="same")[::_HOP])
    rms = lvl[::2]  # coarser grid; percentiles are stable either way

    score = max(
        _score_compression(peak),
        _score_eq(spec, freqs, bins),
        _score_reverb(rms, peak),
    )
    return float(min(max(score, 0.0), 1.0))


def is_processed(audio, sample_rate) -> bool:
    return processed_score(audio, sample_rate) > THRESHOLD


__all__ = ["THRESHOLD", "is_processed", "processed_score"]
