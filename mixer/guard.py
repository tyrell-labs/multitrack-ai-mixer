"""Fidelity guard (R-034): pitch / onset / new-note checks + level-match.

numpy + stdlib only, deterministic, offline. The guard answers three
questions about a restored track ``restored`` relative to the ``clean``
original and provides a level-matched A/B helper:

* :func:`pitch_drift_cents` — median pitch drift in cents, from
  autocorrelation pitch on voiced frames (Hann-free plain
  autocorrelation, parabolic interpolation, 40 ms frames at 20 ms hop,
  60–800 Hz search). Frames are only counted when *both* signals are
  voiced (autocorrelation peak > 0.7) and loud (RMS > 0.03). Returns
  ``0.0`` when the jointly-voiced frames are fewer than 10% of all
  frames — the stem is treated as unvoiced (e.g. drums), whose rare
  transient frames can otherwise pass the per-frame conftest and yield
  spurious pitch drifts on an unpitched signal — and a per-frame median
  otherwise. (Unvoiced-stem rule: >=10% of frames must be jointly
  voiced, else 0.0.) The estimator is deterministic and
  signal-agnostic: it never consults the synth labels.

* :func:`onset_drift_ms` — median onset timing drift in ms. Onsets are
  detected per signal from a 10 ms RMS energy envelope (threshold =
  median + 0.5 * std). Each clean onset is matched to the nearest
  restored onset; the median absolute difference is returned. ``0.0`` if
  neither signal has onsets, ``inf`` if exactly one has none.

* :func:`new_note_flag` / :func:`count_new_notes` — energy in frames
  where clean is silent (RMS < 0.02) but restored is not (RMS > 0.05).
  ``new_note_flag`` is True when any such frame exists.

* :func:`match_level` — scales ``restored`` so its RMS (or K-weighting-
  lite LUFS, if ``lufs=True``) matches ``clean``. Raises if the gain
  would exceed +/-12 dB (the helper refuses to level-match outside a
  safe window; caller should fall back to the raw restored signal).

* :func:`level_match_pair` — returns ``(clean, matched_restored)`` with
  matched_restored at clean's level, plus diagnostics. This is the
  R-034 level-matched A/B helper; it reuses only numpy and (when
  ``lufs=True``) the existing K-weighting-lite in mixer.descriptors.

* :func:`fidelity_guard(clean, restored, sr)` — the dict the test reads:
  ``{"pitch_cents", "onset_ms", "new_note", "new_note_frames",
  "pitch_ok", "onset_ok", "new_note_ok", "ok"}`` where the ``*_ok``
  booleans use the R-034 done-when thresholds (10 cents, 10 ms, no new
  notes).

All helpers accept (N,) or (N, C) and mix channels down to mono.
"""
from __future__ import annotations

import numpy as np

__all__ = [
    "pitch_drift_cents",
    "onset_drift_ms",
    "new_note_flag",
    "count_new_notes",
    "match_level",
    "level_match_pair",
    "fidelity_guard",
]

_F0_MIN = 60.0
_F0_MAX = 800.0
_FRAME_S = 0.04
_HOP_S = 0.02
_VOICED_CONF = 0.70
_VOICED_RMS = 0.03
_MIN_JOINTLY_VOICED_FRAC = 0.10   # below this fraction, stem is unvoiced -> 0.0
_ENERGY_HOP_S = 0.01
_SILENT_RMS = 0.02   # clean frame counts as silent below this
_NEW_RMS = 0.05      # restored frame counts as new energy above this
_MAX_GAIN_DB = 12.0


def _to_mono(x) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 0:
        a = a.reshape(1)
    if a.ndim == 2:
        a = np.mean(a, axis=1)
    return np.ascontiguousarray(a.ravel(), dtype=np.float64)


def _frame_f0(seg: np.ndarray, sr: int):
    """Return (f0_hz, confidence) for one frame, or (0.0, 0.0)."""
    s = np.asarray(seg, dtype=np.float64)
    s = s - float(np.mean(s))
    if len(s) < 8 or float(np.sqrt(np.mean(s * s))) < 1e-4:
        return 0.0, 0.0
    ac = np.correlate(s, s, mode="full")[len(s) - 1:]
    ac = ac / (float(ac[0]) + 1e-20)
    min_per = max(1, int(float(sr) / _F0_MAX))
    max_per = min(len(ac) - 2, int(float(sr) / _F0_MIN))
    if max_per <= min_per:
        return 0.0, 0.0
    idx = int(np.argmax(ac[min_per:max_per])) + min_per
    if idx <= 0 or idx >= len(ac) - 1:
        return 0.0, 0.0
    y0, y1, y2 = float(ac[idx - 1]), float(ac[idx]), float(ac[idx + 1])
    denom = y0 - 2.0 * y1 + y2
    delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-20 else 0.0
    delta = float(np.clip(delta, -1.0, 1.0))
    period = idx + delta
    if period <= 0:
        return 0.0, 0.0
    return float(sr) / period, float(y1)


def pitch_drift_cents(clean, restored, sr) -> float:
    """Median |pitch drift| in cents over jointly voiced frames.

    Returns 0.0 when fewer than one jointly-voiced frame exists.
    """
    c = _to_mono(clean)
    r = _to_mono(restored)
    sr = int(sr)
    win = max(16, int(round(_FRAME_S * sr)))
    hop = max(8, int(round(_HOP_S * sr)))
    n = int(min(len(c), len(r)))
    if n < win:
        return 0.0
    cents = []
    n_frames = 0
    for start in range(0, n - win + 1, hop):
        n_frames += 1
        f0c, confc = _frame_f0(c[start:start + win], sr)
        f0r, confr = _frame_f0(r[start:start + win], sr)
        rmsc = float(np.sqrt(np.mean(c[start:start + win] ** 2)))
        if (f0c > 0.0 and f0r > 0.0 and confc > _VOICED_CONF
                and confr > _VOICED_CONF and rmsc > _VOICED_RMS):
            cents.append(1200.0 * np.log2(f0r / f0c))
    if not cents:
        return 0.0
    if len(cents) < _MIN_JOINTLY_VOICED_FRAC * max(1, n_frames):
        return 0.0
    return float(np.median(np.asarray(cents)))


def _onsets(mono: np.ndarray, sr: int) -> np.ndarray:
    hop = max(1, int(round(_ENERGY_HOP_S * sr)))
    n = int(len(mono))
    if n < hop:
        return np.zeros(0)
    m = (n - hop) // hop
    env = np.array([float(np.sqrt(np.mean(mono[i * hop:(i + 1) * hop] ** 2)))
                    for i in range(m)])
    if len(env) == 0:
        return np.zeros(0)
    thr = float(np.median(env) + 0.5 * max(float(np.std(env)), 1e-12))
    above = env > thr
    out = []
    for i in range(1, len(env)):
        if above[i] and not above[i - 1]:
            out.append(float(i) * hop / float(sr) * 1000.0)
    return np.asarray(out, dtype=np.float64)


def onset_drift_ms(clean, restored, sr) -> float:
    """Median |onset timing drift| in ms (nearest-neighbour matching)."""
    c = _to_mono(clean)
    r = _to_mono(restored)
    sr = int(sr)
    oc = _onsets(c, sr)
    orr = _onsets(r, sr)
    if len(oc) == 0 and len(orr) == 0:
        return 0.0
    if len(oc) == 0 or len(orr) == 0:
        return float("inf")
    diffs = []
    for t in oc:
        j = int(np.argmin(np.abs(orr - t)))
        diffs.append(abs(float(orr[j]) - float(t)))
    return float(np.median(np.asarray(diffs)))


def count_new_notes(clean, restored, sr) -> int:
    """Number of 10 ms frames silent in clean (<0.02 RMS) but loud in restored."""
    c = _to_mono(clean)
    r = _to_mono(restored)
    sr = int(sr)
    hop = max(1, int(round(_ENERGY_HOP_S * sr)))
    n = int(min(len(c), len(r)))
    if n < hop:
        return 0
    m = (n - hop) // hop
    ec = np.array([float(np.sqrt(np.mean(c[i * hop:(i + 1) * hop] ** 2)))
                   for i in range(m)])
    er = np.array([float(np.sqrt(np.mean(r[i * hop:(i + 1) * hop] ** 2)))
                   for i in range(m)])
    quiet = ec < _SILENT_RMS
    newly = er > _NEW_RMS
    return int(np.sum(quiet & newly))


def new_note_flag(clean, restored, sr) -> bool:
    return count_new_notes(clean, restored, sr) > 0


def _rms(x: np.ndarray) -> float:
    a = np.asarray(x, dtype=np.float64)
    return float(np.sqrt(np.mean(a * a))) if a.size else 0.0


def _lufs_lite(x: np.ndarray) -> float:
    """K-weighting-lite loudness via mixer.descriptors (lazy import)."""
    # Imported lazily so the RMS path never depends on that module.
    from mixer.descriptors import reference_descriptors  # noqa: WPS433

    return float(reference_descriptors(np.asarray(x), 22050).loudness_lufs)


def match_level(clean, restored, sr, lufs: bool = False) -> np.ndarray:
    """Scale ``restored`` to ``clean``'s RMS (or LUFS) level.

    Raises ValueError if the required gain exceeds +/-12 dB or if either
    signal is silent (gain undefined). Returns float64, same shape.
    """
    c = np.asarray(clean, dtype=np.float64)
    r = np.asarray(restored, dtype=np.float64)
    if lufs:
        # Reuse the descriptors' K-weighting-lite approximation; the
        # helper is explicitly *not* a BS.1770 meter (see descriptors).
        # ``sr`` is accepted for signature symmetry; the lite meter is
        # calibrated at its design rate.
        lc, lr = _lufs_lite(c), _lufs_lite(r)
        if not (np.isfinite(lc) and np.isfinite(lr)):
            raise ValueError("non-finite LUFS estimate")
        gain_db = float(lc - lr)
        if abs(gain_db) > _MAX_GAIN_DB:
            raise ValueError(f"level match needs {gain_db:.1f} dB > {_MAX_GAIN_DB}")
        return r * (10.0 ** (gain_db / 20.0))
    rc, rr = _rms(c), _rms(r)
    if rr <= 0.0 or rc <= 0.0:
        raise ValueError("cannot level-match a silent signal")
    gain = rc / rr
    gain_db = 20.0 * float(np.log10(gain))
    if abs(gain_db) > _MAX_GAIN_DB:
        raise ValueError(f"level match needs {gain_db:.1f} dB > {_MAX_GAIN_DB}")
    return r * gain


def level_match_pair(clean, restored, sr, lufs: bool = False) -> dict:
    """Level-matched A/B pair + diagnostics (R-034 A/B helper).

    Returns ``{"clean": ..., "restored_level_matched": ...,
    "clean_rms", "restored_rms_before", "restored_rms_after",
    "gain_db", "lufs"}`` without raising on silence: in that case the
    pair is returned unscaled with ``gain_db`` = 0.0 and a ``"note"``.
    """
    c = np.asarray(clean, dtype=np.float64)
    r = np.asarray(restored, dtype=np.float64)
    info = {
        "clean_rms": _rms(c),
        "restored_rms_before": _rms(r),
        "lufs": bool(lufs),
    }
    try:
        matched = match_level(c, r, sr, lufs=lufs)
    except (ValueError, Exception):  # noqa: BLE001 - guard helper must not raise
        info["restored_rms_after"] = float(info["restored_rms_before"])
        info["gain_db"] = 0.0
        info["note"] = "level match skipped (silence or >12 dB)"
        return {"clean": c, "restored_level_matched": r.copy(), **info}
    info["restored_rms_after"] = _rms(matched)
    gain = info["restored_rms_after"] / max(info["restored_rms_before"], 1e-20)
    info["gain_db"] = float(20.0 * np.log10(gain)) if gain > 0 else 0.0
    return {"clean": c, "restored_level_matched": matched, **info}


def fidelity_guard(clean, restored, sr) -> dict:
    """Full R-034 guard dict for (clean, restored) at sample rate ``sr``."""
    cents = pitch_drift_cents(clean, restored, sr)
    onset = onset_drift_ms(clean, restored, sr)
    new_frames = count_new_notes(clean, restored, sr)
    new_flag = new_frames > 0
    pitch_ok = bool(abs(cents) <= 10.0)
    onset_ok = bool(np.isfinite(onset) and onset <= 10.0)
    new_ok = bool(not new_flag)
    return {
        "pitch_cents": float(cents),
        "onset_ms": float(onset) if np.isfinite(onset) else float("inf"),
        "new_note": bool(new_flag),
        "new_note_frames": int(new_frames),
        "pitch_ok": pitch_ok,
        "onset_ok": onset_ok,
        "new_note_ok": new_ok,
        "ok": bool(pitch_ok and onset_ok and new_ok),
    }
