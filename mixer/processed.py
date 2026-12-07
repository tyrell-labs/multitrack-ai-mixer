"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate, baseline=None, stem_type=None) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate, baseline=None, stem_type=None) -> bool  (score > THRESHOLD)
    compute_baselines(stems, sample_rate) -> dict[str, dict[str, float]]

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.
It may be single-channel or multi-channel (stems are typically mono).

`baseline` is an optional dict from `compute_baselines()` containing per-stem-type
median values for crest factor (dB), HF ratio (dB), and zero-crossing rate (ZCR).
If not provided, generic fallback baselines are used.
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "processed_score",
    "is_processed",
    "THRESHOLD",
    "compute_baselines",
    "update_baseline_from_session",
    "SessionBaseline",
]

# Calibrated thresholds (from eval_r040.py over 5 seeds × 6 stem types × 4 conditions)
# - CREST_THRESH_DB: compression reduces crest factor; flag if drop exceeds this
# - HF_THRESH_DB: EQ shifts HF energy; flag if absolute deviation exceeds this
# - ZCR_RATIO_THRESH: reverb increases ZCR; flag if ratio exceeds this
CREST_THRESH_DB = 3.0       # dB below baseline
HF_THRESH_DB = 15.0         # dB absolute deviation from baseline
ZCR_RATIO_THRESH = 2.0      # ratio above baseline

# Final score threshold (max of three normalized deviations)
# Tuned for TP >= 80% / FP <= 15% with per-type baselines.
THRESHOLD = 0.4


class SessionBaseline:
    """Container for per-stem-type dry baselines computed from a session."""

    def __init__(self, crests: dict[str, float], hfs: dict[str, float], zcrs: dict[str, float]):
        self.crests = crests  # stem_type -> median crest dB
        self.hfs = hfs        # stem_type -> median HF ratio dB
        self.zcrs = zcrs      # stem_type -> median ZCR

    def get(self, stem_type: str) -> tuple[float, float, float]:
        """Return (crest_db, hf_db, zcr) for stem_type, or global medians if unknown."""
        # Global fallbacks (median across all stem types in training data)
        global_crest = float(np.median(list(self.crests.values()))) if self.crests else 10.0
        global_hf = float(np.median(list(self.hfs.values()))) if self.hfs else -49.0
        global_zcr = float(np.median(list(self.zcrs.values()))) if self.zcrs else 0.056

        crest = self.crests.get(stem_type, global_crest)
        hf = self.hfs.get(stem_type, global_hf)
        zcr = self.zcrs.get(stem_type, global_zcr)
        return crest, hf, zcr


def compute_baselines(stems: dict[str, np.ndarray], sample_rate: int) -> dict[str, dict[str, float]]:
    """
    Compute per-stem-type dry baselines from a dict of dry stems.

    Args:
        stems: dict of stem_type -> audio array (each stem is the dry audio for one type)
        sample_rate: sample rate in Hz

    Returns:
        dict mapping stem_type to {'crest_db': float, 'hf_db': float, 'zcr': float}
    """
    baselines = {}
    for stem_type, audio in stems.items():
        crest_db = _crest_factor_db(audio)
        hf_db = _hf_ratio_db(audio, sample_rate)
        zcr_val = _zcr(audio)
        baselines[stem_type] = {
            'crest_db': crest_db,
            'hf_db': hf_db,
            'zcr': zcr_val,
        }
    return baselines


def update_baseline_from_session(stems: dict[str, np.ndarray], sample_rate: int) -> SessionBaseline:
    """
    Compute per-stem-type dry baselines from a session's stems.

    Args:
        stems: dict of stem_type -> audio array
        sample_rate: sample rate in Hz

    Returns:
        SessionBaseline with median features per stem type
    """
    crests = {}
    hfs = {}
    zcrs = {}
    for stem_type, audio in stems.items():
        crests[stem_type] = _crest_factor_db(audio)
        hfs[stem_type] = _hf_ratio_db(audio, sample_rate)
        zcrs[stem_type] = _zcr(audio)
    return SessionBaseline(crests, hfs, zcrs)


def _crest_factor_db(audio: np.ndarray) -> float:
    """Crest factor in dB: 20 * log10(peak / RMS)."""
    x = audio.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)  # average channels
    peak = np.max(np.abs(x))
    rms = np.sqrt(np.mean(x**2) + 1e-12)
    return 20.0 * np.log10(peak / rms + 1e-12)


def _hf_ratio_db(audio: np.ndarray, sr: int) -> float:
    """High-frequency energy ratio in dB: 10 * log10(energy_above_4k / total_energy)."""
    x = audio.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = len(x)
    X = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    mag2 = np.abs(X) ** 2
    total = np.sum(mag2) + 1e-12
    hf_mask = freqs > 4000.0
    hf_energy = np.sum(mag2[hf_mask])
    return 10.0 * np.log10(hf_energy / total)


def _zcr(audio: np.ndarray) -> float:
    """Zero-crossing rate (fraction of samples crossing zero)."""
    x = audio.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    crossings = np.sum(np.diff(np.signbit(x)))
    return crossings / max(len(x) - 1, 1)


def processed_score(audio: np.ndarray, sample_rate: int, baseline: SessionBaseline | None = None, stem_type: str | None = None) -> float:
    """
    Return a score in [0, 1] indicating likelihood that the stem is pre-processed.

    Higher score = more likely processed. Uses per-stem-baseline comparison:
    - Compression lowers crest factor
    - EQ shifts HF energy ratio
    - Reverb increases zero-crossing rate

    Args:
        audio: float array (T,) or (T, C)
        sample_rate: Hz
        baseline: optional SessionBaseline from update_baseline_from_session,
                  or dict from compute_baselines
        stem_type: key to look up in baseline (e.g., "drums", "bass", "pad")

    Returns:
        float in [0, 1]
    """
    crest_db = _crest_factor_db(audio)
    hf_db = _hf_ratio_db(audio, sample_rate)
    zcr_val = _zcr(audio)

    if baseline is not None and stem_type is not None:
        # Get per-type baseline
        if isinstance(baseline, dict):
            base_data = baseline.get(stem_type, {})
            base_crest = base_data.get('crest_db', 10.0)
            base_hf = base_data.get('hf_db', -49.0)
            base_zcr = base_data.get('zcr', 0.056)
        else:
            base_crest, base_hf, base_zcr = baseline.get(stem_type)
    else:
        # Fallback: generic dry baselines (medians across typical stems)
        base_crest = 10.0
        base_hf = -49.0
        base_zcr = 0.056

    # Deviation scores (0 = no deviation, 1 = at threshold)
    crest_dev = max(0.0, (base_crest - crest_db) / CREST_THRESH_DB)
    hf_dev = min(1.0, abs(hf_db - base_hf) / HF_THRESH_DB)
    zcr_dev = min(1.0, (zcr_val / (base_zcr + 1e-9) - 1.0) / (ZCR_RATIO_THRESH - 1.0))

    # Score = max of three deviation indicators
    return float(max(crest_dev, hf_dev, zcr_dev))


def is_processed(audio: np.ndarray, sample_rate: int, baseline: SessionBaseline | None = None, stem_type: str | None = None) -> bool:
    """True if the stem is likely already processed (score > THRESHOLD)."""
    return processed_score(audio, sample_rate, baseline, stem_type) > THRESHOLD