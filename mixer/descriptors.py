"""Reference descriptors (R-016). Spec: docs/phase1-contract.md §5.

loudness_lufs here is a *K-weighting-lite approximation* (high-shelf +
high-pass cascades, -0.691 LU offset), not a BS.1770-compliant meter:
no gating, no channel weighting beyond mono/stereo mean. Numbers are
reproducible to 1e-6 on re-run because every step is deterministic
numpy float64 arithmetic with no randomness, no dict-order dependence
and no wall-clock input.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Union

import numpy as np

from .loader import StemData, load_stem

_F0 = 1681.974450955533
_G = 3.999843853973347
_Q1 = 0.7071752369554196
_Q2 = 0.5003270373238773


def _k_weight(mono: np.ndarray, sr: int) -> np.ndarray:
    """K-weighting-lite: first-order high-shelf then high-pass (one-pole forms)."""
    x = mono.astype(np.float64)
    # high-shelf (approximate): y = x + k*(x - lp(x))
    wc = 2 * math.pi * _F0 / sr
    a = math.exp(-wc)
    lp = np.empty_like(x)
    acc = 0.0
    for i, s in enumerate(x):  # one-pole lowpass, deterministic
        acc = a * acc + (1 - a) * s
        lp[i] = acc
    y = x + _G * (x - lp)
    # high-pass via the same one-pole: hp = x - lp2
    acc = 0.0
    hp = np.empty_like(y)
    for i, s in enumerate(y):
        acc = a * acc + (1 - a) * s
        hp[i] = s - acc
    return hp


def _round6(x: float) -> float:
    return float(round(float(x), 6))


def reference_descriptors(path: Union[str, Path, StemData]) -> Dict[str, float]:
    """Finite, reproducible descriptors for a file or StemData. See contract §5."""
    if isinstance(path, StemData):
        stem = path
    else:
        stem = load_stem(path, target_sr=None)  # device-native rate; no resample surprise
    audio = np.asarray(stem.audio, dtype=np.float64)
    sr = int(stem.sample_rate)
    if audio.size == 0 or sr <= 0:
        raise ValueError(f"cannot compute descriptors for empty audio '{stem.source_path}'")
    mono = audio.mean(axis=1)

    # loudness (K-weighting-lite, mean-square, -0.691 LU offset)
    weighted = _k_weight(mono, sr)
    ms = max(float(np.mean(weighted ** 2)), 1e-12)
    loudness = -0.691 + 10.0 * math.log10(ms)
    # RMS only as a fallback sanity check; never mixed into loudness_lufs
    _rms = float(np.sqrt(np.mean(mono ** 2)))

    # spectral centroid (mean over Hann-windowed 2048/1024 frames)
    frame, hop = 2048, 1024
    win = np.hanning(frame)
    freqs = np.fft.rfftfreq(frame, 1.0 / sr)
    cents = []
    for start in range(0, max(1, mono.size - frame + 1), hop):
        seg = mono[start:start + frame]
        if seg.size < frame:
            seg = np.pad(seg, (0, frame - seg.size))
        mag = np.abs(np.fft.rfft(seg * win))
        cents.append(float((mag * freqs).sum() / (mag.sum() + 1e-12)))
    centroid = float(np.mean(cents)) if cents else 0.0

    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))
    crest_db = float(max(0.0, 20.0 * math.log10(peak / rms))) if peak > 0.0 and rms > 0.0 else 0.0

    if audio.shape[1] >= 2:
        left, right = audio[:, 0], audio[:, 1]
        mid, side = (left + right) / 2.0, (left - right) / 2.0
        mid_rms = float(np.sqrt(np.mean(mid ** 2)))
        side_rms = float(np.sqrt(np.mean(side ** 2)))
        width = float(side_rms / (mid_rms + side_rms + 1e-12))
    else:
        width = 0.0

    # dynamic range: 95th vs 10th percentile of 50 ms window RMS (dB)
    win_n = max(1, int(round(0.05 * sr)))
    n_win = mono.size // win_n
    if n_win >= 2:
        rms_w = np.sqrt(np.mean(mono[:n_win * win_n].reshape(n_win, win_n) ** 2, axis=1) + 1e-20)
        p95, p10 = np.percentile(rms_w, 95), np.percentile(rms_w, 10)
        dynamic_range = float(20.0 * math.log10((p95 + 1e-12) / (p10 + 1e-12)))
    else:
        dynamic_range = 0.0

    out = {
        "loudness_lufs": _round6(loudness),
        "spectral_centroid_hz": _round6(centroid),
        "crest_db": _round6(crest_db),
        "stereo_width": _round6(width),
        "dynamic_range_db": _round6(max(0.0, dynamic_range)),
    }
    for k, v in out.items():
        if not math.isfinite(v):
            raise ValueError(f"descriptor {k} is not finite for '{stem.source_path}'")
    return out
