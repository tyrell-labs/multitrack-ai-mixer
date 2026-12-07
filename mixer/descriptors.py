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


# ------------------------------------------------------- BS.1770 gated loudness
_KW_TAPS = 8192  # K-weighting impulse response truncated here (decay < 1e-15 by then at 44.1-48 kHz)


def _biquad_ir(b, a, n: int) -> np.ndarray:
    """Impulse response of a direct-form-I biquad, first n samples."""
    h = np.zeros(n)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(n):
        xi = 1.0 if i == 0 else 0.0
        yi = b[0] * xi + b[1] * x1 + b[2] * x2 - a[0] * y1 - a[1] * y2
        h[i] = yi
        x2, x1, y2, y1 = x1, xi, y1, yi
    return h


def k_weighting_fir(sr: int, n: int = _KW_TAPS) -> np.ndarray:
    """BS.1770-4 K-weighting (pre-filter shelf + RLB high-pass) as an FIR.
    Coefficients are the BS.1770 analogue design evaluated at sr (same as
    docs/real-music/measure.py). Deterministic, numpy only."""
    sr = int(sr)
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = math.tan(math.pi * f0 / sr)
    Vh = 10 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [2 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = math.tan(math.pi * f0 / sr)
    a0 = 1.0 + K / Q + K * K
    b2 = [1.0 / a0, -2.0 / a0, 1.0 / a0]
    a2 = [2 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    h = _biquad_ir(b1, a1, n)
    return np.convolve(h, _biquad_ir(b2, a2, n))[:n]


def bs1770_integrated_lufs(audio: np.ndarray, sr: int) -> float:
    """Gated integrated loudness per ITU-R BS.1770-4 / EBU R128.
    audio: (N,) or (N,C) float; 400 ms blocks, 75 % overlap, absolute gate
    -70 LUFS, relative gate -10 LU. Returns -inf if no block passes."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    sr = int(sr)
    n_taps = min(_KW_TAPS, max(1, x.shape[0]))
    h = k_weighting_fir(sr, n_taps)
    nfft = 1 << int(np.ceil(np.log2(x.shape[0] + n_taps)))
    H = np.fft.rfft(h, nfft)
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * H[:, None], nfft, axis=0)[: x.shape[0]]
    block = int(round(0.4 * sr))
    step = int(round(0.1 * sr))
    if x.shape[0] < block:
        return float("-inf")
    starts = np.arange(0, x.shape[0] - block + 1, step)
    csum = np.concatenate([np.zeros((1, y.shape[1])), np.cumsum(y * y, axis=0)], axis=0)
    ms = (csum[starts + block] - csum[starts]) / block  # (blocks, C)
    z = ms.sum(axis=1)  # unity channel weights (L/R)
    lk = -0.691 + 10.0 * np.log10(z + 1e-300)
    g1 = lk > -70.0
    if not np.any(g1):
        return float("-inf")
    rel = -0.691 + 10.0 * np.log10(np.mean(z[g1]) + 1e-300) - 10.0
    g2 = lk > rel
    if not np.any(g2):
        return float("-inf")
    return float(-0.691 + 10.0 * np.log10(np.mean(z[g2]) + 1e-300))
