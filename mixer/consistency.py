"""Album consistency report (R-025).

Compares loudness and tonal balance across the songs of an album and
reports the spread/distance, so a reviewer can see at a glance whether
the songs sit together or drift apart.

Why not reuse mixer/descriptors.py?  ``reference_descriptors`` takes a
file path or ``StemData`` (not a raw mix array), computes a K-weighting-
lite LUFS figure and a windowed-frame spectral centroid, and has no
tonal-tilt helper.  Its API and its windowed centroid do not match the
contract here (raw mono/stereo array in, single-rFFT centroid, tilt at
1 kHz), so this module implements small deterministic numpy versions
instead.  numpy only; no new dependencies.  All outputs are plain
Python floats/strings/dicts, i.e. JSON-serializable.

Definitions (per song, mono mix = channel sum for stereo):
  loudness_db        RMS dBFS of the mono mix: 20*log10(RMS).  This is
                     RMS dBFS, *not* LUFS; it is used because it is
                     trivially reproducible and monotonic with level.
                     Silence is floored at RMS = 1e-12 (-240 dB), so the
                     value is always finite.
  spectral_centroid_hz
                     magnitude-weighted mean frequency of a single
                     rFFT of the whole mono mix.
  tonal_tilt         10*log10(high-band / low-band energy), energy =
                     sum(|X|^2) of the same rFFT, split at 1000 Hz
                     (low: f < 1000 Hz, high: f >= 1000 Hz).  Positive
                     means bright, negative means dark.  Each band gets
                     a 1e-12 floor so silence yields a finite 0.0-ish
                     tilt instead of NaN.

Album level:
  loudness_spread_db  max - min of per-song loudness_db.
  loudness_std_db     population standard deviation (ddof=0).
  tonal_distances     pairwise Euclidean distance on the normalized
                     tonal vector (centroid_hz/1000, tonal_tilt), keyed
                     "a|b" in dict insertion order.
  mean_tonal_distance mean of the pairwise distances.

A single song (or none) is handled gracefully: spread/std 0.0, no
pairwise distances, mean distance 0.0.  Non-finite samples in an input
mix are treated as 0.0 so every returned value stays finite.
"""
from __future__ import annotations

import itertools
import math
from typing import Dict, Mapping

import numpy as np

_SPLIT_HZ = 1000.0
_EPS = 1e-12


def _round6(x: float) -> float:
    return float(round(float(x), 6))


def _as_mono(mix) -> np.ndarray:
    """Mix (T,) or (T,2) -> 1-D float64 mono (channel sum), finite."""
    a = np.asarray(mix, dtype=np.float64)
    if a.ndim == 1:
        mono = a
    elif a.ndim == 2 and a.shape[1] == 2:
        mono = a.sum(axis=1)
    else:
        raise ValueError(f"mix must have shape (T,) or (T,2), got {a.shape}")
    if mono.size == 0:
        raise ValueError("mix is empty")
    return np.nan_to_num(mono, nan=0.0, posinf=0.0, neginf=0.0)


def song_descriptors(mix, sample_rate) -> Dict[str, float]:
    """Descriptors for one song. See module docstring for definitions."""
    sr = float(sample_rate)
    if not math.isfinite(sr) or sr <= 0:
        raise ValueError(f"sample_rate must be positive and finite, got {sample_rate!r}")
    mono = _as_mono(mix)

    rms = float(np.sqrt(np.mean(mono ** 2)))
    loudness_db = 20.0 * math.log10(max(rms, _EPS))

    mag = np.abs(np.fft.rfft(mono))
    freqs = np.fft.rfftfreq(mono.size, 1.0 / sr)
    centroid = float((mag * freqs).sum() / (mag.sum() + _EPS))

    power = mag ** 2
    low = float(power[freqs < _SPLIT_HZ].sum())
    high = float(power[freqs >= _SPLIT_HZ].sum())
    tilt = 10.0 * math.log10((high + _EPS) / (low + _EPS))

    out = {
        "loudness_db": _round6(loudness_db),
        "spectral_centroid_hz": _round6(centroid),
        "tonal_tilt": _round6(tilt),
    }
    for k, v in out.items():
        if not math.isfinite(v):
            raise ValueError(f"descriptor {k} is not finite: {v!r}")
    return out


def album_consistency_report(songs: Mapping[str, object], sample_rate) -> dict:
    """Consistency report over an album: {name: mix}. See module docstring."""
    per_song = {name: song_descriptors(mix, sample_rate) for name, mix in songs.items()}

    loudness = [d["loudness_db"] for d in per_song.values()]
    if loudness:
        spread = float(max(loudness) - min(loudness))
        std = float(np.std(np.asarray(loudness, dtype=np.float64)))
    else:
        spread = 0.0
        std = 0.0

    def tonal_vec(d: Dict[str, float]):
        return np.array([d["spectral_centroid_hz"] / 1000.0, d["tonal_tilt"]])

    tonal_distances: Dict[str, float] = {}
    for a, b in itertools.combinations(per_song.keys(), 2):
        dist = float(np.linalg.norm(tonal_vec(per_song[a]) - tonal_vec(per_song[b])))
        tonal_distances[f"{a}|{b}"] = _round6(dist)

    mean_dist = float(np.mean(list(tonal_distances.values()))) if tonal_distances else 0.0

    return {
        "per_song": per_song,
        "loudness_spread_db": _round6(spread),
        "loudness_std_db": _round6(std),
        "tonal_distances": tonal_distances,
        "mean_tonal_distance": _round6(mean_dist),
    }
