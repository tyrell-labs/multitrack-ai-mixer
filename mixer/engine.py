"""Rendering engine (R-017/R-018/R-019). Spec: docs/phase2-design.md sections 4-5.

numpy + stdlib only, offline, deterministic. All audio is float64
(N, C) with C in {1, 2}. Loudness is the K-weighting-lite from
mixer/descriptors.py (NOT BS.1770 gated) - see loudness_model in info dicts.
"""
from __future__ import annotations

import hashlib
import math
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from mixer.descriptors import bs1770_integrated_lufs, reference_descriptors
from mixer.loader import MixerError, StemData

__all__ = [
    "MixerError", "CHAIN_RANGES", "validate_chain", "default_chain_for",
    "apply_chain", "compute_balance", "master_mix", "master",
    "write_wav", "design_biquad", "apply_biquad", "true_peak_db",
    "untouched_chain", "interpolate_chain", "effective_chain", "apply_chain_respect",
]

# ---------------------------------------------------------------- CHAIN_RANGES
CHAIN_RANGES: Dict[str, Tuple[float, float]] = {
    "hpf_freq_hz": (20.0, 500.0),
    "low_shelf_freq_hz": (40.0, 500.0),
    "low_shelf_gain_db": (-12.0, 12.0),
    "peak_freq_hz": (100.0, 8000.0),
    "peak_gain_db": (-12.0, 12.0),
    "peak_q": (0.5, 8.0),
    "high_shelf_freq_hz": (2000.0, 12000.0),
    "high_shelf_gain_db": (-12.0, 12.0),
    "comp_threshold_db": (-40.0, 0.0),
    "comp_ratio": (1.0, 20.0),
    "comp_attack_ms": (0.1, 100.0),
    "comp_release_ms": (10.0, 1000.0),
    "gain_db": (-24.0, 24.0),
}
# The spec example uses shorter keys; accept them as aliases.
_ALIASES = {
    "hpf_freq": "hpf_freq_hz", "hpf_hz": "hpf_freq_hz",
    "low_shelf_freq": "low_shelf_freq_hz", "low_shelf_gain": "low_shelf_gain_db",
    "peak_freq": "peak_freq_hz", "peak_gain": "peak_gain_db",
    "high_shelf_freq": "high_shelf_freq_hz",
    "high_shelf_gain": "high_shelf_gain_db",
    "comp_threshold": "comp_threshold_db", "comp_ratio": "comp_ratio",
    "comp_attack": "comp_attack_ms", "comp_release": "comp_release_ms",
    }
_DEFAULTS: Dict[str, float] = {
    "hpf_freq_hz": 40.0, "low_shelf_freq_hz": 120.0, "low_shelf_gain_db": 0.0,
    "peak_freq_hz": 1000.0, "peak_gain_db": 0.0, "peak_q": 0.7071,
    "high_shelf_freq_hz": 6000.0, "high_shelf_gain_db": 0.0,
    "comp_threshold_db": -18.0, "comp_ratio": 2.0,
    "comp_attack_ms": 10.0, "comp_release_ms": 150.0, "gain_db": 0.0,
}

def _canon(cfg: dict) -> dict:
    out = {}
    for k, v in dict(cfg).items():
        out[_ALIASES.get(k, k)] = v
    return out

def validate_chain(cfg: Any) -> dict:
    """Validate a chain dict against CHAIN_RANGES. Missing keys are filled
    with defaults; unknown keys / non-numeric / out-of-range raise MixerError.
    Returned chain contains every CHAIN_RANGES key (plain floats)."""
    if not isinstance(cfg, dict):
        raise MixerError(f"chain must be a dict, got {type(cfg).__name__}")
    c = _canon(cfg)
    unknown = set(c) - set(CHAIN_RANGES)
    if unknown:
        raise MixerError(f"unknown chain keys: {sorted(unknown)}")
    out: Dict[str, float] = {}
    for k, (lo, hi) in CHAIN_RANGES.items():
        v = c.get(k, _DEFAULTS[k])
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise MixerError(f"chain[{k!r}] must be a finite number, got {v!r}")
        v = float(v)
        if v < lo or v > hi:
            raise MixerError(f"chain[{k!r}]={v} out of safe range [{lo}, {hi}]")
        out[k] = v
    return out

_PRESETS: Dict[str, Dict[str, float]] = {
    "drums":       {"hpf_freq_hz": 40,  "low_shelf_gain_db": 0,  "peak_gain_db": 0,  "high_shelf_gain_db": 2, "comp_threshold_db": -18, "comp_ratio": 3.0},
    "bass":        {"hpf_freq_hz": 35,  "low_shelf_gain_db": 2,  "peak_gain_db": 0,  "high_shelf_gain_db": -2, "comp_threshold_db": -18, "comp_ratio": 3.0},
    "keys":        {"hpf_freq_hz": 60,  "low_shelf_gain_db": 0,  "peak_gain_db": 0,  "high_shelf_gain_db": 1, "comp_threshold_db": -20, "comp_ratio": 2.0},
    "pad":         {"hpf_freq_hz": 80,  "low_shelf_gain_db": 0,  "peak_gain_db": 0,  "high_shelf_gain_db": 1, "comp_threshold_db": -22, "comp_ratio": 1.5},
    "guitar-lead": {"hpf_freq_hz": 70,  "low_shelf_gain_db": 0,  "peak_gain_db": 2,  "high_shelf_gain_db": 1, "comp_threshold_db": -18, "comp_ratio": 2.5},
    "bvox":        {"hpf_freq_hz": 80,  "low_shelf_gain_db": 0,  "peak_gain_db": 3,  "high_shelf_gain_db": 2, "comp_threshold_db": -16, "comp_ratio": 3.0},
    "default":     {"hpf_freq_hz": 40,  "low_shelf_gain_db": 0,  "peak_gain_db": 0,  "high_shelf_gain_db": 0, "comp_threshold_db": -18, "comp_ratio": 2.0},
}

def default_chain_for(label: str) -> dict:
    """Neutral default chain for an instrument label (hint only, never ground truth)."""
    key = str(label).strip().lower() if label is not None else "default"
    preset = _PRESETS.get(key, _PRESETS["default"])
    return validate_chain(dict(preset))

# ---------------------------------------------------------------- DSP helpers
def design_biquad(kind: str, f0: float, sr: int, gain_db: float = 0.0, q: float = 0.7071) -> np.ndarray:
    """RBJ Audio-EQ-Cookbook coefficients [b0,b1,b2,a0,a1,a2] with a0 normalised to 1."""
    if sr <= 0 or not (0 < f0 < sr / 2.0):
        raise MixerError(f"invalid biquad f0={f0} sr={sr}")
    if q <= 0:
        raise MixerError(f"invalid biquad Q={q}")
    w = 2.0 * math.pi * float(f0) / float(sr)
    cw, sw = math.cos(w), math.sin(w)
    alpha = sw / (2.0 * q)
    A = 10.0 ** (float(gain_db) / 40.0)
    kind = str(kind).lower().replace("_", "-")
    if kind in ("lowpass", "lowshelf-low", "lowshelf"):
        pass
    if kind == "highpass":
        b0, b1, b2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2
        a0, a1, a2 = 1 + alpha, -2 * cw, 1 - alpha
    elif kind == "lowpass":
        b0, b1, b2 = (1 - cw) / 2, (1 - cw), (1 - cw) / 2
        a0, a1, a2 = 1 + alpha, -2 * cw, 1 - alpha
    elif kind == "peak":
        b0, b1, b2 = 1 + alpha * A, -2 * cw, 1 - alpha * A
        a0, a1, a2 = 1 + alpha / A, -2 * cw, 1 - alpha / A
    elif kind in ("lowshelf", "low-shelf"):
        sq = 2.0 * math.sqrt(A) * alpha
        b0, b1, b2 = A * ((A + 1) + (A - 1) * cw + sq), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sq)
        a0, a1, a2 = (A + 1) - (A - 1) * cw + sq, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sq
    elif kind in ("highshelf", "high-shelf"):
        sq = 2.0 * math.sqrt(A) * alpha
        b0, b1, b2 = A * ((A + 1) - (A - 1) * cw + sq), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sq)
        a0, a1, a2 = (A + 1) + (A - 1) * cw + sq, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sq
    else:
        raise MixerError(f"unknown biquad kind {kind!r}")
    return np.array([b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0], dtype=np.float64)

def apply_biquad(audio: np.ndarray, coeffs: np.ndarray) -> np.ndarray:
    """Direct-form-I biquad, applied per channel. Zero initial state (deterministic)."""
    x = np.asarray(audio, dtype=np.float64)
    b0, b1, b2, _, a1, a2 = (float(c) for c in coeffs)
    y = np.empty_like(x)
    for ch in range(x.shape[1]):
        x1 = x2 = y1 = y2 = 0.0
        col = x[:, ch]
        out = y[:, ch]
        for i in range(col.shape[0]):
            s = col[i]
            v = b0 * s + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            out[i] = v
            x2, x1, y2, y1 = x1, s, y1, v
    return y

def _onepole_coeff(ms: float, sr: int) -> float:
    tc = max(float(ms), 0.0) / 1000.0
    if tc <= 0:
        return 0.0
    return math.exp(-1.0 / (tc * float(sr)))

def _compress(audio: np.ndarray, sr: int, thr_db: float, ratio: float, atk_ms: float, rel_ms: float) -> np.ndarray:
    if ratio <= 1.0:
        return audio.copy()
    mono = np.max(np.abs(audio), axis=1)  # detector: max abs across channels
    a_atk, a_rel = _onepole_coeff(atk_ms, sr), _onepole_coeff(rel_ms, sr)
    env = np.empty_like(mono)
    acc = 0.0
    for i, s in enumerate(mono):
        a = a_atk if s > acc else a_rel
        acc = a * acc + (1.0 - a) * s
        env[i] = acc
    with np.errstate(divide="ignore"):
        env_db = 20.0 * np.log10(np.maximum(env, 1e-12))
    gr_db = np.where(env_db > thr_db, (env_db - thr_db) * (1.0 - 1.0 / ratio), 0.0)
    gain = 10.0 ** (-gr_db / 20.0)
    return audio * gain[:, None]

def _as_2d(audio: Any) -> np.ndarray:
    a = np.asarray(audio, dtype=np.float64)
    if a.ndim == 1:
        a = a[:, None]
    if a.ndim != 2 or a.shape[1] not in (1, 2) or a.shape[0] == 0:
        raise MixerError(f"audio must be (N,C) with C in {{1,2}}, got shape {a.shape}")
    if not np.all(np.isfinite(a)):
        raise MixerError("audio contains non-finite samples")
    return a

# ---------------------------------------------------------------- apply_chain
def apply_chain(audio: Any, sr: int, chain: Optional[dict] = None) -> Tuple[np.ndarray, dict]:
    """Apply HPF -> [low-shelf, peak, high-shelf] -> compressor -> gain.

    Returns (out, info). No-clip trim: linear peak scale so max|c| == 0.99
    (only scaled down, never up); info records peak_before/after and trim."""
    if not isinstance(sr, int) or sr <= 0:
        raise MixerError(f"sr must be positive int, got {sr!r}")
    x = _as_2d(audio)
    cfg = validate_chain(chain or {})
    y = apply_biquad(x, design_biquad("highpass", cfg["hpf_freq_hz"], sr))
    if cfg["low_shelf_gain_db"] != 0.0:
        y = apply_biquad(y, design_biquad("lowshelf", cfg["low_shelf_freq_hz"], sr, cfg["low_shelf_gain_db"]))
    if cfg["peak_gain_db"] != 0.0:
        y = apply_biquad(y, design_biquad("peak", cfg["peak_freq_hz"], sr, cfg["peak_gain_db"], cfg["peak_q"]))
    if cfg["high_shelf_gain_db"] != 0.0:
        y = apply_biquad(y, design_biquad("highshelf", cfg["high_shelf_freq_hz"], sr, cfg["high_shelf_gain_db"]))
    y = _compress(y, sr, cfg["comp_threshold_db"], cfg["comp_ratio"], cfg["comp_attack_ms"], cfg["comp_release_ms"])
    if cfg["gain_db"] != 0.0:
        y = y * (10.0 ** (cfg["gain_db"] / 20.0))
    peak_before = float(np.max(np.abs(y))) if y.size else 0.0
    trim = 1.0
    if peak_before > 0.99:
        trim = 0.99 / peak_before
        y = y * trim
    peak_after = float(np.max(np.abs(y))) if y.size else 0.0
    info = {"peak_before": peak_before, "peak_after": peak_after, "trim": trim,
            "clipped": bool(peak_before > 0.99), "chain": dict(cfg), "sr": int(sr)}
    return y, info

# ---------------------------------------------------------------- balance
def _lufs(audio: np.ndarray, sr: int) -> float:
    try:
        d = reference_descriptors(StemData(audio=np.ascontiguousarray(audio, dtype=np.float64), sr=int(sr), name="track", source_path=""))
        return float(d["loudness_lufs"])
    except Exception:
        rms = float(np.sqrt(np.mean(audio ** 2))) if audio.size else 0.0
        return float(20.0 * math.log10(rms)) if rms > 0 else -70.0

def _centroid(audio: np.ndarray, sr: int) -> float:
    try:
        d = reference_descriptors(StemData(audio=np.ascontiguousarray(audio, dtype=np.float64), sr=int(sr), name="track", source_path=""))
        return float(d["spectral_centroid_hz"])
    except Exception:
        return 1000.0

def _band(centroid: float) -> str:
    if centroid < 500.0:
        return "low"
    if centroid <= 4000.0:
        return "mid"
    return "high"

def compute_balance(stems: Any, reference: Optional[Any] = None) -> Dict[str, Any]:
    """Per-band dominant ducking + bus ceiling.

    For each track compute band energy in (0-500, 500-4000, 4000-Nyquist) Hz
    via Hann-windowed rfft (magnitude^2 summed per band, channels summed).
    Per band, share = E_i / sum(E); if share > 0.5 duck dominant track by
    max(-12, -(share-0.5)*24) dB (most negative across bands wins).
    Deterministic; gains_db aligned to input; bus_ceiling_dbfs=-1.0.
    """
    if isinstance(stems, dict):
        stems = [stems]
    if isinstance(stems, np.ndarray):
        stems = [stems]
    try:
        tracks = list(stems)
    except TypeError:
        raise MixerError("compute_balance: stems must be an iterable of stems") from None
    if not tracks:
        raise MixerError("compute_balance: no stems")
    audios, names, srs = [], [], []
    for t in tracks:
        if isinstance(t, dict):
            if "audio" not in t and "samples" not in t:
                raise MixerError("compute_balance: invalid stem: dict without 'audio'/'samples'")
            a = _as_2d(t.get("audio", t.get("samples")))
            names.append(str(t.get("name") or t.get("label") or f"track{len(names)}"))
            srs.append(int(t.get("sr") or t.get("sample_rate") or 22050))
        elif isinstance(t, (np.ndarray, list, tuple)):
            try:
                a = _as_2d(t)
            except MixerError as exc:
                raise MixerError(f"compute_balance: invalid raw audio stem: {exc}") from exc
            names.append(f"track{len(names)}")
            srs.append(22050)
        else:
            raw = getattr(t, "audio", None)
            if raw is None:
                raise MixerError(f"compute_balance: invalid stem {type(t).__name__!r}: expected dict, ndarray, or object with .audio")
            a = _as_2d(raw)
            names.append(str(getattr(t, "name", f"track{len(names)}")))
            srs.append(int(getattr(t, "sr", getattr(t, "sample_rate", 22050)) or 22050))
        audios.append(a)
    n = max(a.shape[0] for a in audios)
    processed = []
    for t, a in zip(tracks, audios):
        chain = t.get("chain") if isinstance(t, dict) else getattr(t, "chain", None)
        if chain:
            try:
                a2, _ = apply_chain(a, chain)
            except Exception:
                a2 = a
        else:
            a2 = a
        if a2.shape[0] < n:
            a2 = np.pad(a2, ((0, n - a2.shape[0]), (0, 0)))
        processed.append(a2)
    sr0 = srs[0] if srs else 22050
    bands_edges = [(0.0, 500.0), (500.0, 4000.0), (4000.0, sr0 / 2.0)]
    band_names = ["low", "mid", "high"]
    E = np.zeros((len(processed), 3), dtype=np.float64)
    centroids = []
    for i, a in enumerate(processed):
        # spectral centroid (Hz) for info compat
        try:
            mono = np.mean(a, axis=1) if a.shape[1] > 1 else a[:, 0]
            spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
            freqs_c = np.fft.rfftfreq(len(mono), 1.0 / float(srs[i]))
            centroids.append(float(np.sum(freqs_c * spec) / np.sum(spec)) if np.sum(spec) > 0 else 0.0)
        except Exception:
            centroids.append(0.0)
        # per-band energy: sum over channels of Hann rfft power
        for ch in range(a.shape[1]):
            x = a[:, ch]
            spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
            freqs = np.fft.rfftfreq(len(x), 1.0 / float(srs[i]))
            for b, (lo, hi) in enumerate(bands_edges):
                E[i, b] += float(spec[(freqs >= lo) & (freqs < hi)].sum())
    gains = [0.0] * len(processed)
    shares = [0.0] * len(processed)
    bands = ["mid"] * len(processed)
    for b in range(3):
        tot = float(E[:, b].sum())
        if tot <= 0:
            continue
        for i in range(len(processed)):
            share = float(E[i, b] / tot)
            if share > shares[i]:
                shares[i] = share
                bands[i] = band_names[b]
            if share > 0.5:
                duck = max(-12.0, -((share - 0.5) * 24.0))
                gains[i] = min(gains[i], float(duck))
    gains = [float(g) for g in gains]
    return {
        "gains_db": gains,
        "names": names,
        "shares": [float(s_) for s_ in shares],
        "bands": bands,
        "centroids_hz": [float(c) for c in centroids],
        "bus_ceiling_dbfs": -1.0,
        "baseline": {"gains_db": [0.0] * len(tracks)},
        "chosen": {"gains_db": gains, "bus_ceiling_dbfs": -1.0},
        "reference": reference,
    }


def _true_peak(audio: np.ndarray) -> float:
    """4x FFT-sinc oversampled peak (linear). Per channel."""
    peak = 0.0
    for ch in range(audio.shape[1]):
        x = audio[:, ch]
        if x.size == 0:
            continue
        n = x.shape[0]
        spec = np.fft.rfft(x)
        padded = np.zeros(4 * n + 1, dtype=np.complex128)
        m = spec.shape[0]
        padded[:m] = spec
        up = np.fft.irfft(padded, n=4 * n)
        peak = max(peak, float(np.max(np.abs(up))) * 4.0 if up.size else 0.0)
    return peak

def true_peak_db(audio: Any) -> float:
    a = _as_2d(audio)
    tp = _true_peak(a)
    return float(20.0 * math.log10(tp)) if tp > 0 else -70.0

def _limit(audio: np.ndarray, sr: int, ceiling_lin: float) -> np.ndarray:
    """Brick-wall limiter: peak detector, gain = min(1, ceiling/peak) smoothed."""
    y = audio.copy()
    peak = np.max(np.abs(y), axis=1)
    # 1ms look-ahead approximated by shifting detector back; release 50ms smoothing on gain.
    look = max(1, int(round(sr * 0.001)))
    shifted = np.empty_like(peak)
    if look < len(peak):
        shifted[: len(peak) - look] = peak[look:]
        shifted[len(peak) - look:] = peak[-1]
    else:
        shifted[:] = peak
    target = np.minimum(1.0, ceiling_lin / np.maximum(shifted, 1e-12))
    a_rel = _onepole_coeff(50.0, sr)
    g = np.empty_like(target)
    acc = 1.0
    for i, t in enumerate(target):
        if t < acc:  # attack instant (brick-wall)
            acc = float(t)
        else:
            acc = a_rel * acc + (1.0 - a_rel) * float(t)
        g[i] = acc
    return y * g[:, None]
def _soft_limit(audio: np.ndarray, sr: int, ceiling_lin: float) -> np.ndarray:
    """Gentle soft-clip limiter: soft knee at 0.85*ceiling, excess compressed
    by 0.35, sample-clipped to ceiling, iterated up to 20x checking 4x
    oversampled true peak. Falls back to proportional gain scaling (which
    scales true peak linearly) so TP <= ceiling is always achievable."""
    y = np.asarray(audio, dtype=np.float64).copy()
    if y.size == 0 or not np.any(y):
        return y
    thresh = 0.85 * ceiling_lin
    excess = 0.35
    for _ in range(20):
        tp = _true_peak(y)
        if tp <= ceiling_lin:
            return y
        a = np.abs(y)
        over = a > thresh
        if np.any(over):
            y = np.where(over, np.sign(y) * (thresh + (a - thresh) * excess), y)
        y = np.clip(y, -ceiling_lin, ceiling_lin)
    tp = _true_peak(y)
    if tp > ceiling_lin:
        y = y * (ceiling_lin / tp)
    return y


def master_mix(audio: Any, sr: int, target_lufs: float = -14.0, max_tp_db: float = -1.0, **kw: Any) -> Tuple[np.ndarray, dict]:
    """Gain to target LUFS (K-weighting-lite) + soft limiter to max_tp_db.

    Aliases: ceiling_dbtp / ceiling_db / max_true_peak_db. Gain -> limit ->
    if loudness dropped >1 LU below target, re-apply gain and re-limit, up
    to 5 times. Limiter always achieves TP <= ceiling (no raise)."""
    for _k in ("ceiling_dbtp", "ceiling_db", "max_true_peak_db"):
        if _k in kw:
            max_tp_db = float(kw[_k]); break
    sr = int(sr)
    # Safety margin: aim 0.2 dB below the requested ceiling so TP cannot
    # land within 0.05 dB of it (e.g. -1.001 vs -1.0). Costs <0.2 LU.
    ceiling_lin = 10.0 ** ((float(max_tp_db) - 0.2) / 20.0)
    y = _as_2d(audio).copy()
    if not np.any(y):
        info = {"achieved_lufs": float(_lufs(y, sr)), "achieved_true_peak_dbtp": -70.0,
                "target_lufs": float(target_lufs), "max_tp_db": float(max_tp_db)}
        return y, info
    # 1) Gain-only convergence on gated BS.1770 integrated loudness (<=5 steps, +-0.3 LU).
    #    Gain is applied before limiting so loudness is converged first.
    for _ in range(5):
        meas = bs1770_integrated_lufs(y, sr)
        diff = float(target_lufs) - meas
        if not math.isfinite(diff) or abs(diff) <= 0.3:
            break
        y = y * (10.0 ** (diff / 20.0))
    # 2) True-peak ceiling enforced LAST (soft limiter only if the converged gain overshoots).
    if _true_peak(y) > ceiling_lin:
        y = _soft_limit(y, sr, ceiling_lin)
    info = {
        "achieved_lufs": float(bs1770_integrated_lufs(y, sr)),
        "achieved_true_peak_dbtp": float(true_peak_db(y)),
        "target_lufs": float(target_lufs),
        "max_tp_db": float(max_tp_db),
        "loudness_model": "ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)",
    }
    return y, info

def master(*args: Any, **kwargs: Any) -> Tuple[np.ndarray, dict]:
    return master_mix(*args, **kwargs)

# ---------------------------------------------------------------- write_wav
def write_wav(path: Union[str, Path], audio: Any, sr: int) -> str:
    """Write float64 (N,C) as 16-bit PCM WAV (stdlib wave). Returns sha256 hex."""
    a = _as_2d(audio)
    if not isinstance(sr, int) or sr <= 0:
        raise MixerError(f"sr must be positive int, got {sr!r}")
    if float(np.max(np.abs(a))) > 1.0 + 1e-9:
        raise MixerError("write_wav: max(abs) > 1.0; trim/limit before writing")
    pcm = np.clip(np.rint(a * 32767.0), -32768, 32767).astype("<i2")
    p = Path(path)
    if p.parent and str(p.parent) not in ("", "."):
        p.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(int(a.shape[1]))
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------- respect (R-041)
_RESPECT_GROUPS = {
    "eq": ("hpf_freq_hz", "low_shelf_freq_hz", "low_shelf_gain_db", "peak_freq_hz", "peak_gain_db", "peak_q", "high_shelf_freq_hz", "high_shelf_gain_db"),
    "comp": ("comp_threshold_db", "comp_ratio", "comp_attack_ms", "comp_release_ms"),
    "gain": ("gain_db",),
}
_RESPECT_ALIASES = {"eq": "eq", "equaliser": "eq", "equalizer": "eq", "comp": "comp", "compressor": "comp", "gain": "gain"}

def untouched_chain(proposal: Optional[dict] = None) -> dict:
    """Validated chain with all gain params 0.0, comp_ratio 1.0, gain_db 0.0.

    This is the untouched baseline. Freq/Q/threshold/attack/release are
    taken from proposal if given, else defaults; all gains are neutral
    (low/high shelf and peak gains 0.0) and comp_ratio is 1.0 (no
    compression) and gain_db is 0.0.
    """
    base = validate_chain(proposal if proposal is not None else {})
    base["low_shelf_gain_db"] = 0.0
    base["peak_gain_db"] = 0.0
    base["high_shelf_gain_db"] = 0.0
    base["comp_ratio"] = 1.0
    base["gain_db"] = 0.0
    return validate_chain(base)

def interpolate_chain(base: dict, proposal: dict, t: float) -> dict:
    """Per-parameter linear interpolation base+(proposal-base)*t for every chain key."""
    try:
        t = float(t)
    except Exception:
        raise MixerError(f"t must be a number in [0,1], got {t!r}")
    if not (0.0 <= t <= 1.0):
        raise MixerError(f"t must be in [0,1], got {t!r}")
    b = validate_chain(base)
    p = validate_chain(proposal)
    out = {k: float(b[k] + (p[k] - b[k]) * t) for k in CHAIN_RANGES}
    return validate_chain(out)

def effective_chain(proposal: dict, respect_pct: float = 100.0, allowed: Any = ("eq", "comp", "gain")) -> dict:
    """Chain where only allowed groups move from untouched toward proposal by respect_pct."""
    try:
        respect_pct = float(respect_pct)
    except Exception:
        raise MixerError(f"respect_pct must be a number in [0,100], got {respect_pct!r}")
    if not (0.0 <= respect_pct <= 100.0):
        raise MixerError(f"respect_pct must be in [0,100], got {respect_pct!r}")
    if isinstance(allowed, str):
        allowed = (allowed,)
    norm = []
    for g in allowed:
        key = _RESPECT_ALIASES.get(str(g).strip().lower())
        if key is None:
            raise MixerError(f"unknown respect group: {g!r}")
        if key not in norm:
            norm.append(key)
    untouched = untouched_chain(proposal)
    prop = validate_chain(proposal)
    interp = interpolate_chain(untouched, prop, respect_pct / 100.0)
    out = dict(untouched)
    for g in norm:
        for k in _RESPECT_GROUPS[g]:
            out[k] = float(interp[k])
    return validate_chain(out)

def apply_chain_respect(audio: Any, sr: int, proposal: dict, respect_pct: float = 100.0, allowed: Any = ("eq",)) -> Tuple[np.ndarray, dict]:
    """Render apply_chain with effective_chain(proposal, respect_pct, allowed)."""
    eff = effective_chain(proposal, respect_pct=respect_pct, allowed=allowed)
    out, info = apply_chain(audio, sr, eff)
    info = dict(info)
    info["respect_pct"] = float(respect_pct)
    info["allowed"] = allowed
    info["effective_chain"] = dict(eff)
    return out, info
