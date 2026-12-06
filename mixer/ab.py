"""A/B pack (R-029): level-matched pair + manifest. stdlib+numpy, offline."""
from __future__ import annotations
import json, math, wave
from pathlib import Path
from typing import Any, Tuple
import numpy as np
from mixer.descriptors import reference_descriptors
from mixer.loader import StemData

__all__ = ["level_match_pair", "make_ab_pack"]

def _as2d(a):
    x = np.asarray(a, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    return np.ascontiguousarray(x, dtype=np.float64)

def _lufs(audio, sr):
    x = _as2d(audio)
    stem = StemData(audio=x, sample_rate=int(sr), channels=int(x.shape[1]) if x.ndim == 2 else 1, source_path="")
    return float(reference_descriptors(stem)["loudness_lufs"])

def level_match_pair(a: Any, b: Any, sr: int) -> Tuple[np.ndarray, np.ndarray, dict]:
    """Adjust ONLY a scalar gain on b so its LUFS matches a. Returns (a2,b2,info)."""
    a2 = _as2d(a)
    b_arr = _as2d(b)
    lufs_a = _lufs(a2, sr)
    lufs_b_before = _lufs(b_arr, sr)
    silent = (b_arr.size == 0) or (float(np.max(np.abs(b_arr))) == 0.0 if b_arr.size else True)
    gain_db = 0.0 if silent else float(lufs_a - lufs_b_before)
    b2 = b_arr * (10.0 ** (gain_db / 20.0)) if not silent else b_arr.copy()
    lufs_b_after = _lufs(b2, sr)
    info = {"lufs_a": float(lufs_a), "lufs_b_before": float(lufs_b_before), "lufs_b_after": float(lufs_b_after), "gain_db_applied": float(gain_db), "diff_lufs": float(abs(lufs_a - lufs_b_after))}
    return a2, b2, info

def _write_wav(path, audio, sr):
    x = _as2d(audio)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    if peak > 0.99:
        x = x * (0.99 / peak)
    pcm = np.clip(np.rint(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(int(x.shape[1])); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())

def make_ab_pack(a: Any, b: Any, sr: int, out_dir: Any) -> dict:
    """Level-match, write A.wav/B.wav (16-bit PCM, peak-norm only if >0.99), write manifest.json."""
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    a2, b2, info = level_match_pair(a, b, sr)
    _write_wav(out / "A.wav", a2, sr)
    _write_wav(out / "B.wav", b2, sr)
    manifest = {"sr": int(sr), "files": ["A.wav", "B.wav"], "lufs_a": float(info["lufs_a"]), "lufs_b": float(info["lufs_b_after"]), "diff_lufs": float(info["diff_lufs"])}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
