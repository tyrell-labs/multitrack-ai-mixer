"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate) -> bool  (score > THRESHOLD)

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.  It ma
"""
import numpy as np

SR = 22050

# A single crest-factor based feature.  Compressed/stem-with-effects have
# lower crest factor than dry audio, so we flag when the factor is small.
#   score = clip((THRESHOLD_DB - crest_db) / K, 0, 1)
#   is_processed  = score > THRESHOLD_DB_ACTUAL

# Target: >=80% processed flagged, <=15% dry false positives.
# From the diagnostic: dry median ~9.97 dB, compressed median ~4.89 dB.
# We pick crest < 5.0 dB => processed, which maps to score > 0.5.

_K = 4.0   # width of the score transition
_THRESHOLD_DB = 5.0   # crest-factor threshold in dB (below this => processed)
_THRESHOLD_SCORE = 0.5   # score threshold for is_processed

def _crest_factor_db(audio: np.ndarray) -> float:
    """Return 20*log10(peak/rms) in dB for mono or per-channel max."""
    audio = np.asarray(audio, dtype=np.float64)
    if audio.ndim == 1:
        rms = np.sqrt(np.mean(audio ** 2))
        peak = np.max(np.abs(audio))
    else:
        # multi-channel: compute per-channel and take the max crest
        peaks = np.max(np.abs(audio), axis=0)
        rmses = np.sqrt(np.mean(audio ** 2, axis=0))
        crest = 20.0 * np.log10(np.maximum(peaks / rmses, 1e-10))
        return float(np.max(crest))

    if rms == 0 or peak == 0:
        return float("inf")
    return float(20.0 * np.log10(max(peak / rms, 1e-10)))


def processed_score(audio: np.ndarray, sample_rate: int = SR) -> float:
    """Return a score in [0.0, 1.0] where higher => more likely processed.

    The score is based on crest factor: low crest factor (compression, reverb,
    EQ) gives scores near 1, high crest factor (dry) gives scores near 0.
    """
    cf_db = _crest_factor_db(audio)
    score = max(0.0, min(1.0, (_THRESHOLD_DB - cf_db) / _K))
    return float(score)


def is_processed(audio: np.ndarray, sample_rate: int = SR) -> bool:
    """Return True if the audio is likely pre-processed (score > THRESHOLD)."""
    return processed_score(audio, sample_rate) > _THRESHOLD_SCORE


# Module-level threshold used by the old API style; kept for compatibility.
# Users should call is_processed(score) or check processed_score directly.
THRESHOLD = _THRESHOLD_SCORE  # 0.5 means score > 0.5 => processed
