"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate) -> bool  (score > THRESHOLD)

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.
It may contain NaNs; they are ignored.
"""

from __future__ import annotations

import math
import numpy as np

# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------


def _crest_factor_db(audio: np.ndarray) -> float:
    """Peak-to-RMS ratio in dB, max across channels."""
    a = np.asarray(audio, dtype=np.float64)
    if a.ndim == 1:
        a = a[:, np.newaxis]
    peaks = np.max(np.abs(a), axis=0)
    rmses = np.sqrt(np.mean(a**2, axis=0))
    # avoid div/0
    ratio = np.maximum(peaks / (rmses + 1e-10), 1e-10)
    return float(20.0 * np.log10(np.max(ratio)))


def _hf_ratio_db(audio: np.ndarray, sr: int) -> float:
    """Ratio of energy above 4 kHz to total energy, in dB."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, np.newaxis]
    # average channels
    x = np.mean(x, axis=1)
    n = len(x)
    if n == 0:
        return -100.0
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, d=1.0 / sr)
    mag2 = np.abs(X) ** 2
    total = np.sum(mag2)
    if total <= 0:
        return -100.0
    hf_mask = f > 4000
    hf_energy = np.sum(mag2[hf_mask])
    # +1e-10 avoids log(0) when hf_energy == 0
    return 10.0 * math.log10(hf_energy / total + 1e-10)


def _zcr(audio: np.ndarray) -> float:
    """Zero-crossing rate, averaged across channels."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, np.newaxis]
    x = np.mean(x, axis=1)
    signs = np.sign(x)
    zc = np.sum(np.diff(signs) != 0)
    return float(zc / max(len(x) - 1, 1))


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

# Feature thresholds derived from diagnostic data (5 seeds × 6 stems, 5 s @ 22.05 kHz):
# Dry stems:   crest median ~10 dB, p10 ~9 dB;  HF median ~-48 dB, p90 ~-10 dB
# EQ:          crest median ~15 dB;            HF median ~-32 dB (shifted up ~16 dB)
# Reverb:      crest median ~12 dB;            HF median ~-48 dB (similar to dry)
# Compression: crest median ~4.9 dB (low);     HF median ~-29 dB

# Crest factor score: 1 when crest < 6 dB, 0 when crest >= 9 dB, linear in between
CREST_THRESH_DB = 6.0
CREST_K = 3.0

# HF ratio score: 1 when |hf - (-50)| >= 6 dB, 0 when hf == -50 dB
# Dry stems cluster around -50 dB (low score); EQ shifts up (high score)
DRY_HF_CENTER_DB = -50.0
HF_WIDTH_DB = 6.0

# ZCR score: reverb increases ZCR; dry max ~0.09, reverb p90 ~0.19
ZCR_THRESH = 0.09
ZCR_K = 0.04

# Final threshold: score > THRESHOLD => processed
THRESHOLD = 0.5


def processed_score(audio: np.ndarray, sample_rate: int) -> float:
    """Return a score in [0, 1] indicating likelihood of being pre-processed.

    Combines three independent features:
      * Low crest factor -> compression
      * High-frequency energy deviation from dry baseline -> EQ
      * High zero-crossing rate -> reverb
    """
    # Compute features
    crest_db = _crest_factor_db(audio)
    hf_db = _hf_ratio_db(audio, sample_rate)
    zcr_val = _zcr(audio)

    # Normalize each to [0, 1] where 1 = likely processed
    crest_score = np.clip((CREST_THRESH_DB - crest_db) / CREST_K, 0.0, 1.0)
    hf_score = np.clip(abs(hf_db - DRY_HF_CENTER_DB) / HF_WIDTH_DB, 0.0, 1.0)
    zcr_score = np.clip((zcr_val - ZCR_THRESH) / ZCR_K, 0.0, 1.0)

    # Any feature strongly indicating processing is sufficient
    return float(max(crest_score, hf_score, zcr_score))


def is_processed(audio: np.ndarray, sample_rate: int) -> bool:
    """True if the stem is likely already processed (score > THRESHOLD)."""
    return processed_score(audio, sample_rate) > THRESHOLD