import numpy as np
import tempfile
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from mixer.loader import load_stem
from mixer.synth import generate_session

SR = 22050
DURATION = 5.0
SEEDS = [42, 7, 1, 2, 3]
INSTRUMENTS = ["drums", "bass", "keys", "pad", "guitar-lead", "bvox"]
_HOP = 2048


def apply_eq(audio):
    x = np.asarray(audio, dtype=np.float64)
    mono = np.mean(x, axis=1) if x.ndim == 2 else x
    spec = np.fft.rfft(mono)
    freqs = np.fft.rfftfreq(len(mono), 1.0 / SR)
    tilt_gain = np.power(10, 0.002 * (freqs - 1000) / 200.0)
    tilt_gain[freqs < 80] = 0.3
    bump = np.exp(-0.5 * ((freqs - 3200) / 300) ** 2) * 5.0
    spec = spec * tilt_gain * (1.0 + bump)
    y = np.fft.irfft(spec, n=len(mono))
    y = y / (np.max(np.abs(y)) + 1e-12) * 0.8
    if x.ndim == 2:
        y = np.stack([y, y], axis=1)
    return y


def apply_reverb(audio):
    x = np.asarray(audio, dtype=np.float64)
    mono = np.mean(x, axis=1) if x.ndim == 2 else x
    ir_len = int(0.6 * SR)
    t = np.arange(ir_len) / SR
    rng = np.random.RandomState(0)
    ir = rng.randn(ir_len) * np.exp(-3.0 * t)
    ir = ir / (np.sqrt(np.sum(ir ** 2)) + 1e-12)
    y = np.convolve(mono, ir)[:len(mono)]
    y = y / (np.max(np.abs(y)) + 1e-12) * 0.8
    if x.ndim == 2:
        y = np.stack([y, y], axis=1)
    return y


def apply_compression(audio):
    x = np.asarray(audio, dtype=np.float64)
    mono = np.mean(x, axis=1) if x.ndim == 2 else x
    y = np.tanh(3.5 * mono)
    m = np.max(np.abs(y))
    y = y / m * 0.9 if m > 0 else y
    if x.ndim == 2:
        y = np.stack([y, y], axis=1)
    return y


def spectral_features(mono):
    peak = float(np.max(np.abs(mono)))
    rm = float(np.sqrt(np.mean(mono ** 2))) + 1e-12
    crest = peak / rm
    frame_len = 2048
    n_frames = len(mono) // frame_len
    if n_frames == 0:
        floor = 0.0
    else:
        frame_rms = np.sqrt(np.mean(mono[:n_frames * frame_len].reshape(n_frames, frame_len) ** 2, axis=1))
        floor = float(np.percentile(frame_rms, 10)) / peak if peak > 0 else 0.0
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1.0 / SR)
    e3k = float(np.sum(spec[(freqs >= 3000) & (freqs <= 3400)]))
    e2k = float(np.sum(spec[(freqs >= 2000) & (freqs <= 3000)]))
    e5k = float(np.sum(spec[(freqs >= 5000) & (freqs <= 6000)]))
    bump = e3k / (e2k + e5k + 1e-12)
    e_hf = float(np.sum(spec[(freqs >= 5000) & (freqs <= SR / 2)]))
    e_lf = float(np.sum(spec[(freqs >= 40) & (freqs <= 1000)]))
    tilt = e_hf / (e_lf + 1e-12)
    return crest, tilt, bump, floor


def collect_session(seed):
    meta = generate_session(seed + 1, sr=SR, duration=DURATION)
    feats = {"dry": [], "eq": [], "reverb": [], "comp": []}
    for stem_info in meta["stems"]:
        fname = stem_info["filename"]
        audio = load_stem(os.path.join(tmp_dir, fname), target_sr=SR).audio
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        c, t, b, f = spectral_features(mono)
        feats["dry"].append((c, t, b, f))
        proc = apply_eq(audio)
        mono2 = proc.mean(axis=1) if proc.ndim == 2 else proc
        c, t, b, f = spectral_features(mono2)
        feats["eq"].append((c, t, b, f))
        proc = apply_reverb(audio)
        mono3 = proc.mean(axis=1) if proc.ndim == 2 else proc
        c, t, b, f = spectral_features(mono3)
        feats["reverb"].append((c, t, b, f))
        proc = apply_compression(audio)
        mono4 = proc.mean(axis=1) if proc.ndim == 2 else proc
        c, t, b, f = spectral_features(mono4)
        feats["comp"].append((c, t, b, f))
    return feats


with tempfile.TemporaryDirectory() as tmp_dir:
    all_feats = {}
    for seed in SEEDS:
        feats = collect_session(seed)
        for cond in ["dry", "eq", "reverb", "comp"]:
            all_feats.setdefault(cond, []).extend(feats[cond])
    feat_names = ["crest", "tilt", "bump32", "floor"]
    for cond in ["dry", "eq", "reverb", "comp"]:
        arr = np.array(all_feats[cond])
        print(f"\n=== {cond.upper()} ===")
        for j, name in enumerate(feat_names):
            col = arr[:, j]
            p10 = float(np.percentile(col, 10))
            p50 = float(np.percentile(col, 50))
            p90 = float(np.percentile(col, 90))
            print(f"  {name:>8}: p10={p10: 8.4f} p50={p50: 8.4f} p90={p90: 8.4f}")
        print(f"  n={len(arr)}")
