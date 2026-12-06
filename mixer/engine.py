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

from mixer.descriptors import reference_descriptors
from mixer.loader import MixerError, StemData

__all__ = [
    "MixerError", "CHAIN_RANGES", "validate_chain", "default_chain_for",
    "apply_chain", "compute_balance", "master_mix", "master",
    "write_wav", "design_biquad", "apply_biquad", "true_peak_db",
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
    "gain": "gain_db",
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
    """Dominant-band ducking + bus ceiling.

    stems: list of dicts {name/label, audio, chain?} (or StemData-like with
    .audio/.name). Duck: within centroid band, share = E_i / sum_band(E),
    E = mean-square energy; if share > 0.5, duck by
    min((share-0.5)*12, 12) dB... as (share-0.5)*12 dB, floor -12 dB.
    Returns dict with gains_db (list, aligned to input), bus_ceiling_dbfs=-1.0,
    plus per-track shares/details for audit."""
    if isinstance(stems, dict):
        stems = [stems]
    tracks = list(stems)
    if not tracks:
        raise MixerError("compute_balance: no stems")
    audios, names = [], []
    for t in tracks:
        if isinstance(t, dict):
            a = _as_2d(t.get("audio", t.get("samples")))
            names.append(str(t.get("name") or t.get("label") or f"track{len(names)}"))
        else:  # StemData-like
            a = _as_2d(getattr(t, "audio"))
            names.append(str(getattr(t, "name", f"track{len(names)}")))
        audios.append(a)
    n = max(a.shape[0] for a in audios)
    # balance is evaluated on processed audio if chain present (as in design 5.1)
    processed = []
    for t, a in zip(tracks, audios):
        chain = t.get("chain") if isinstance(t, dict) else getattr(t, "chain", None)
        if chain:
            # sr from track dict if present else 22050 default matching descriptors call
            sr = int(t.get("sr", 22050)) if isinstance(t, dict) else 22050
            a, _ = apply_chain(a, sr, chain)
        if a.shape[0] < n:
            a = np.pad(a, ((0, n - a.shape[0]), (0, 0)))
        processed.append(a)
    sr0 = 22050
    if isinstance(tracks[0], dict) and tracks[0].get("sr"):
        sr0 = int(tracks[0]["sr"])
    energies = np.array([float(np.mean(a ** 2)) for a in processed], dtype=np.float64)
    centroids = [_centroid(a, sr0) for a in processed]
    bands = [_band(c) for c in centroids]
    gains = [0.0] * len(tracks)
    shares = [0.0] * len(tracks)
    for band in ("low", "mid", "high"):
        idx = [i for i, b in enumerate(bands) if b == band]
        total = float(sum(energies[i] for i in idx))
        if total <= 0:
            continue
        for i in idx:
            share = float(energies[i] / total)
            shares[i] = share
            if share > 0.5:
                gains[i] = float(max(-12.0, -((share - 0.5) * 12.0)))
    return {
        "gains_db": [float(g) for g in gains],
        "names": names,
        "shares": [float(s) for s in shares],
        "bands": bands,
        "centroids_hz": [float(c) for c in centroids],
        "bus_ceiling_dbfs": -1.0,
        "baseline": {"gains_db": [0.0] * len(tracks)},
        "chosen": {"gains_db": [float(g) for g in gains], "bus_ceiling_dbfs": -1.0},
        "reference": reference,
    }

# ---------------------------------------------------------------- master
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

def master_mix(audio: Any, sr: int, target_lufs: float = -14.0, max_tp_db: float = -1.0, **kw: Any) -> Tuple[np.ndarray, dict]:
    """Gain to target LUFS (K-weighting-lite) + true-peak limiter to max_tp_db.

    Aliases: ceiling_dbtp / ceiling_db / max_true_peak_db. Iterative:
    gain -> limit -> re-measure, max 3 passes; raises MixerError if still over."""
    if "ceiling_dbtp" in kw:
        max_tp_db = float(kw["ceiling_dbtp"])
    if "ceiling_db" in kw:
        max_tp_db = float(kw["ceiling_db"])
    if not isinstance(sr, int) or sr <= 0:
        raise MixerError(f"sr must be positive int, got {sr!r}")
    if not (-30.0 <= float(target_lufs) <= -8.0):
        raise MixerError(f"target_lufs {target_lufs} out of [-30, -8]")
    if float(max_tp_db) > -0.5:
        raise MixerError(f"max_tp_db {max_tp_db} must be <= -0.5")
    x = _as_2d(audio).copy()
    ceiling_lin = 10.0 ** (float(max_tp_db) / 20.0)
    measured = _lufs(x, sr)
    gain_db = float(target_lufs) - measured
    y = x * (10.0 ** (gain_db / 20.0))
    events = 0
    tp_db = true_peak_db(y)
    sample_peak = float(np.max(np.abs(y))) if y.size else 0.0
    for _ in range(3):
        if tp_db <= float(max_tp_db) + 1e-9 and sample_peak <= ceiling_lin + 1e-12:
            break
        y = _limit(y, sr, ceiling_lin)
        events += 1
        # hard-clip backstop to exact ceiling (sample peak)
        y = np.clip(y, -ceiling_lin, ceiling_lin)
        tp_db = true_peak_db(y)
        sample_peak = float(np.max(np.abs(y))) if y.size else 0.0
        # re-measure loudness; limiter may have dropped it - restore gain if headroom allows
        if sample_peak < ceiling_lin - 1e-6:
            short = float(target_lufs) - _lufs(y, sr)
            if abs(short) > 0.01:
                y = y * (10.0 ** (short / 20.0))
                y = np.clip(y, -ceiling_lin, ceiling_lin)
                tp_db = true_peak_db(y)
    if tp_db > float(max_tp_db) + 0.05 or sample_peak > ceiling_lin + 1e-9:
        raise MixerError(f"master_mix: cannot meet true-peak ceiling {max_tp_db} dB (got {tp_db:.2f} dBTP)")
    info = {
        "achieved_lufs": float(_lufs(y, sr)),
        "achieved_true_peak_dbtp": float(true_peak_db(y)),
        "sample_peak_dbfs": float(20.0 * math.log10(sample_peak)) if sample_peak > 0 else -70.0,
        "gain_db": float(gain_db),
        "limiter_events": int(events),
        "target_lufs": float(target_lufs),
        "max_tp_db": float(max_tp_db),
        "loudness_model": "k-weighting-lite (not BS.1770 gated)",
        "true_peak_method": "4x FFT sinc oversampling per channel",
        "sr": int(sr),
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
