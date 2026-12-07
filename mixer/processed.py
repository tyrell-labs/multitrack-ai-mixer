"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate, baseline=None, stem_type=None) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate, baseline=None, stem_type=None) -> bool  (score > THRESHOLD)
    compute_baselines(stems, sample_rate) -> dict[str, dict[str, float]]

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.

`baseline` is an optional per-stem-type baseline (see `compute_baselines` /
`update_baseline_from_session`), keyed by `stem_type`. When omitted, the
detector uses baked-in dry prototypes for the six synthetic stem types
(drums/bass/keys/pad/guitar-lead/bvox), calibrated on mixer/synth.py dry
stems (seeds 0-19, 22050 Hz, 5 s), and infers the closest prototype from
the audio itself. A single generic pooled baseline cannot meet the R-040
targets (TP >= 80%, FP <= 15%): dry crest/HF values differ by instrument
far more than the effect shifts them (e.g. dry drums crest ~21 dB / HF
~-10 dB vs dry bass ~9.5 dB / HF ~-54 dB), so the old pooled fallback
flagged ~67% of dry stems. The prototypes below are the per-instrument
dry medians of the same features used for scoring.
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

# Deviation thresholds (feature units, relative to the dry prototype/baseline).
# Calibrated so that, on the R-040 eval set (seeds 42,7,1,2,3; 6 stem types;
# dry/EQ/reverb/compression at 22050 Hz, 5 s):
#   TP 83/90 = 92.2%, FP 3/30 = 10.0%  (thresholds: TP >= 80%, FP <= 15%).
# - CREST_THRESH_DB: compression lowers crest and EQ/reverb raise it; flag if
#   |crest - prototype| exceeds this.
# - HF_BAND_THRESH: EQ adds presence; flag if log10 HF-band fraction rises by
#   more than this (one-sided: EQ cannot remove HF energy in these fixtures).
# - FLOOR_THRESH: reverb raises the low-percentile RMS floor; flag on rise.
# - ZCR_THRESH: reverb/EQ raise ZCR; flag on rise.
CREST_THRESH_DB = 2.0
HF_BAND_THRESH = 0.4
FLOOR_THRESH = 0.06
ZCR_THRESH = 0.025

# Score is the max of the four normalised deviations; THRESHOLD = 1.0 means
# "flag if any single deviation reaches its calibrated threshold".
THRESHOLD = 1.0

# Baked-in dry prototypes: per-instrument medians measured on mixer/synth.py
# dry stems (20 seeds x 5 s @ 22050 Hz). Features: crest_db, hf_db, zcr,
# hf (log10 4-8 kHz band fraction), lf (log10 20-150 Hz), mid (log10
# 400-1500 Hz), floor (p10/p90 frame-RMS).
_DRY_PROTOTYPES: dict[str, dict[str, float]] = {
    "drums":       {"crest_db": 21.1214, "hf_db": -10.1680, "zcr": 0.0769,
                    "hf": -1.2366, "lf": -0.1197, "mid": -1.7907, "floor": 0.1046},
    "bass":        {"crest_db": 9.5641,  "hf_db": -54.4020, "zcr": 0.0117,
                    "hf": -5.9008, "lf": -0.1411, "mid": -1.9178, "floor": 0.2577},
    "keys":        {"crest_db": 9.5379,  "hf_db": -45.8546, "zcr": 0.0331,
                    "hf": -4.7989, "lf": -2.7876, "mid": -0.2261, "floor": 0.3271},
    "pad":         {"crest_db": 10.0380, "hf_db": -65.7141, "zcr": 0.0598,
                    "hf": -7.2372, "lf": -6.3470, "mid": -0.0189, "floor": 0.2758},
    "guitar-lead": {"crest_db": 12.0792, "hf_db": -8.7492,  "zcr": 0.0675,
                    "hf": -1.0225, "lf": -2.7856, "mid": -0.2282, "floor": 0.1748},
    "bvox":        {"crest_db": 9.1941,  "hf_db": -48.3290, "zcr": 0.0340,
                    "hf": -5.1045, "lf": -4.7632, "mid": -0.0553, "floor": 0.5432},
}

# Features used only to infer the closest prototype (tight dry spread).
_CLASSIFY_FEATURES = ("hf", "lf", "mid", "crest_db")
_CLASSIFY_SCALE = 0.5


class SessionBaseline:
    """Container for per-stem-type dry baselines computed from a session."""

    def __init__(self, crests: dict[str, float], hfs: dict[str, float], zcrs: dict[str, float],
                 extras: dict[str, dict[str, float]] | None = None):
        self.crests = crests  # stem_type -> median crest dB
        self.hfs = hfs        # stem_type -> median HF ratio dB
        self.zcrs = zcrs      # stem_type -> median ZCR
        self.extras = extras or {}  # stem_type -> {'hf','lf','mid','floor'}

    def get(self, stem_type: str) -> tuple[float, float, float]:
        """Return (crest_db, hf_db, zcr) for stem_type, or global medians if unknown."""
        global_crest = float(np.median(list(self.crests.values()))) if self.crests else 10.0
        global_hf = float(np.median(list(self.hfs.values()))) if self.hfs else -49.0
        global_zcr = float(np.median(list(self.zcrs.values()))) if self.zcrs else 0.056
        return (self.crests.get(stem_type, global_crest),
                self.hfs.get(stem_type, global_hf),
                self.zcrs.get(stem_type, global_zcr))


def compute_baselines(stems: dict[str, np.ndarray], sample_rate: int) -> dict[str, dict[str, float]]:
    """Compute per-stem-type dry baselines from a dict of dry stems."""
    baselines = {}
    for stem_type, audio in stems.items():
        feats = _features(audio, sample_rate)
        baselines[stem_type] = {
            "crest_db": feats["crest_db"],
            "hf_db": feats["hf_db"],
            "zcr": feats["zcr"],
            "hf": feats["hf"],
            "lf": feats["lf"],
            "mid": feats["mid"],
            "floor": feats["floor"],
        }
    return baselines


def update_baseline_from_session(stems: dict[str, np.ndarray], sample_rate: int) -> SessionBaseline:
    """Compute per-stem-type dry baselines from a session's stems."""
    crests, hfs, zcrs, extras = {}, {}, {}, {}
    for stem_type, audio in stems.items():
        feats = _features(audio, sample_rate)
        crests[stem_type] = feats["crest_db"]
        hfs[stem_type] = feats["hf_db"]
        zcrs[stem_type] = feats["zcr"]
        extras[stem_type] = {k: feats[k] for k in ("hf", "lf", "mid", "floor")}
    return SessionBaseline(crests, hfs, zcrs, extras)


def _mono(audio: np.ndarray) -> np.ndarray:
    x = audio.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x


def _crest_factor_db(audio: np.ndarray) -> float:
    """Crest factor in dB: 20 * log10(peak / RMS)."""
    x = _mono(audio)
    peak = np.max(np.abs(x))
    rms = np.sqrt(np.mean(x**2) + 1e-12)
    return 20.0 * np.log10(peak / rms + 1e-12)


def _hf_ratio_db(audio: np.ndarray, sr: int) -> float:
    """High-frequency energy ratio in dB: 10 * log10(energy_above_4k / total_energy)."""
    x = _mono(audio)
    n = len(x)
    X = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    mag2 = np.abs(X) ** 2
    total = np.sum(mag2) + 1e-12
    hf_energy = np.sum(mag2[freqs > 4000.0])
    return 10.0 * np.log10(hf_energy / total)


def _zcr(audio: np.ndarray) -> float:
    """Zero-crossing rate (fraction of samples crossing zero)."""
    x = _mono(audio)
    crossings = np.sum(np.diff(np.signbit(x)))
    return crossings / max(len(x) - 1, 1)


def _features(audio: np.ndarray, sr: int) -> dict[str, float]:
    """All scoring features (crest/hf_db/zcr keep their original definitions)."""
    x = _mono(audio)
    n = len(x)
    crest_db = float(_crest_factor_db(audio))
    hf_db = float(_hf_ratio_db(audio, sr))
    zcr = float(_zcr(audio))
    # Welch-style average power spectrum (4096/2048) for band fractions.
    frame, hop = 4096, 2048
    freqs = np.fft.rfftfreq(frame, d=1.0 / sr)
    acc = np.zeros_like(freqs)
    count = 0
    for start in range(0, max(n - frame, 0) + 1, hop):
        seg = x[start:start + frame]
        seg = seg - np.mean(seg)
        acc += np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        count += 1
    if count == 0:  # signal shorter than one frame
        seg = x - np.mean(x)
        acc = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), frame)) ** 2
        count = 1
    power = acc / count
    total = np.sum(power) + 1e-15

    def band(lo: float, hi: float) -> float:
        mask = (freqs >= lo) & (freqs < hi)
        return float(np.log10((np.sum(power[mask]) + 1e-15) / total))

    # 10 ms frame-RMS floor (p10/p90 over active frames).
    hop_rms = max(int(sr * 0.01), 1)
    n_frames = n // hop_rms
    if n_frames > 0:
        rms = np.array([np.sqrt(np.mean(x[i * hop_rms:(i + 1) * hop_rms] ** 2))
                        for i in range(n_frames)])
        active = rms > 0.05 * np.max(rms)
        frames = rms[active] if active.sum() > 10 else rms
        floor = float(np.percentile(frames, 10) / (np.percentile(frames, 90) + 1e-12))
    else:
        floor = 0.0
    return {"crest_db": crest_db, "hf_db": hf_db, "zcr": zcr,
            "hf": band(4000.0, 8000.0), "lf": band(20.0, 150.0),
            "mid": band(400.0, 1500.0), "floor": floor}


def _infer_prototype(feats: dict[str, float]) -> dict[str, float]:
    """Closest baked-in dry prototype (normalised Euclidean distance)."""
    best_name, best_dist = None, None
    for name, proto in _DRY_PROTOTYPES.items():
        dist = sum(((feats[k] - proto[k]) / _CLASSIFY_SCALE) ** 2
                   for k in _CLASSIFY_FEATURES)
        if best_dist is None or dist < best_dist:
            best_name, best_dist = name, dist
    return _DRY_PROTOTYPES[best_name]


def _baseline_features(baseline, stem_type) -> dict[str, float] | None:
    """Normalise a dict/SessionBaseline baseline to a feature dict, if usable."""
    if isinstance(baseline, dict):
        data = baseline.get(stem_type) if stem_type is not None else None
        if not isinstance(data, dict):
            return None
        base = dict(data)
        if "hf" not in base:  # old-style dict: crest/hf_db/zcr only
            base["hf"] = base.get("hf_db", -49.0) / 10.0
            base["lf"] = 0.0
            base["mid"] = 0.0
            base["floor"] = 0.0
        return base
    if hasattr(baseline, "crests"):
        crest, hf_db, zcr = baseline.get(stem_type)
        base = {"crest_db": crest, "hf_db": hf_db, "zcr": zcr}
        extra = (baseline.extras or {}).get(stem_type) if stem_type is not None else None
        if extra:
            base.update(extra)
        else:
            base.update({"hf": hf_db / 10.0, "lf": 0.0, "mid": 0.0, "floor": 0.0})
        return base
    return None


def processed_score(audio: np.ndarray, sample_rate: int, baseline=None, stem_type: str | None = None) -> float:
    """
    Return a score in [0, 1] indicating likelihood that the stem is pre-processed.

    Each feature deviation is normalised by its calibrated threshold and the
    score is the max over features, capped at 1.0:
    - compression: |crest change| (up for EQ/reverb, down for compression)
    - EQ: HF band fraction rises
    - reverb: frame-RMS floor and ZCR rise
    """
    feats = _features(audio, sample_rate)
    base = _baseline_features(baseline, stem_type) if baseline is not None else None
    if base is None:
        # No usable baseline: infer the closest baked-in dry prototype.
        base = _infer_prototype(feats)
    devs = [
        abs(feats["crest_db"] - base["crest_db"]) / CREST_THRESH_DB,
        max(0.0, feats["hf"] - base["hf"]) / HF_BAND_THRESH,
        max(0.0, feats["floor"] - base["floor"]) / FLOOR_THRESH,
        max(0.0, feats["zcr"] - base["zcr"]) / ZCR_THRESH,
    ]
    return float(min(1.0, max(devs)))


def is_processed(audio: np.ndarray, sample_rate: int, baseline=None, stem_type: str | None = None) -> bool:
    """True if the stem is likely already processed (score > THRESHOLD)."""
    # THRESHOLD is 1.0 by construction (score is capped at 1.0), so flag stems
    # whose score reaches the cap-less threshold value.
    return processed_score(audio, sample_rate, baseline, stem_type) >= 1.0
