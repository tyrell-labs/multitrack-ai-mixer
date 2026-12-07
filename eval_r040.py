"""Evaluation of R-040 per-stem-baseline detection logic."""

import os
import sys
import tempfile

sys.path.insert(0, "/work")
import numpy as np
from mixer.processed import _crest_factor_db, _hf_ratio_db, _zcr
from mixer.synth import generate_session
from mixer.loader import load_stem

SR = 22050
DURATION = 5.0
SEEDS = [42, 7, 1, 2, 3]


def get_features(audio, sr):
    return {
        "crest": _crest_factor_db(audio),
        "hf": _hf_ratio_db(audio, sr),
        "zcr": _zcr(audio),
    }


def apply_eq(audio):
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, np.newaxis]
    out = np.zeros_like(x)
    for c in range(x.shape[1]):
        y = x[:, c]
        n = len(y)
        Y = np.fft.rfft(y)
        f = np.fft.rfftfreq(n, d=1.0 / SR)
        gain = np.ones_like(f)
        gain[f < 80] = 0.0
        gain += 3.0 / (1 + ((f - 3000.0) / 1500.0) ** 2)
        gain[f > 8000] *= 10 ** (1.5 / 20)
        Y *= gain
        out[:, c] = np.fft.irfft(Y, n=n)
    return np.float32(out)


try:
    from scipy.signal import fftconvolve as _fftconvolve
except Exception:  # scipy not available: numpy FFT convolution (mathematically equivalent)
    def _fftconvolve(a, b):
        n = len(a) + len(b) - 1
        nfft = 1 << (n - 1).bit_length()
        return np.fft.irfft(np.fft.rfft(a, nfft) * np.fft.rfft(b, nfft), nfft)[:n]


def apply_reverb(audio, seed=123):
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, np.newaxis]
    rng = np.random.default_rng(seed)
    n = len(x)
    ir_len = int(0.8 * SR)
    t = np.arange(ir_len) / SR
    ir = np.exp(-t * 3.0) * rng.normal(0, 1, ir_len)
    ir = ir / np.sqrt(np.sum(ir**2) + 1e-10)
    out = np.zeros_like(x)
    for c in range(x.shape[1]):
        out[:, c] = 0.7 * x[:, c] + 0.3 * _fftconvolve(x[:, c], ir)[:n]
    return np.float32(out)


def apply_compression(audio):
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, np.newaxis]
    out = np.zeros_like(x)
    for c in range(x.shape[1]):
        y = x[:, c]
        thresh = 0.3
        ratio = 4.0
        abs_y = np.abs(y)
        mask = abs_y > thresh
        y_comp = y.copy()
        y_comp[mask] = np.sign(y[mask]) * (thresh + (abs_y[mask] - thresh) / ratio)
        rms_b = np.sqrt(np.mean(y**2))
        rms_a = np.sqrt(np.mean(y_comp**2))
        if rms_a > 0:
            y_comp *= rms_b / rms_a
        out[:, c] = y_comp
    return np.float32(out)


def run_threshold(crest_thresh, hf_thresh, zcr_ratio_thresh):
    tp = 0
    tp_total = 0
    fp = 0
    fp_total = 0
    tp_by_cond = {"eq": 0, "reverb": 0, "compression": 0}

    for seed in SEEDS:
        with tempfile.TemporaryDirectory() as tmp:
            meta = generate_session(seed, tmp, sr=SR, duration=DURATION)

            stems_data = {}
            for stem in meta["stems"]:
                inst = stem["instrument"]
                audio = load_stem(os.path.join(tmp, stem["filename"]), target_sr=SR).audio
                stems_data[inst] = audio

            # Dry baseline: median across all dry stems
            dry_features = {inst: get_features(audio, SR) for inst, audio in stems_data.items()}
            med_crest_dry = np.median([f["crest"] for f in dry_features.values()])
            med_hf_dry = np.median([f["hf"] for f in dry_features.values()])
            med_zcr_dry = np.median([f["zcr"] for f in dry_features.values()])

            # FP: each dry stem against baseline
            for sf in dry_features.values():
                crest_delta = sf["crest"] - med_crest_dry
                hf_delta = sf["hf"] - med_hf_dry
                zcr_ratio = sf["zcr"] / (med_zcr_dry + 1e-9)
                if (
                    crest_delta < -crest_thresh
                    or abs(hf_delta) > hf_thresh
                    or zcr_ratio > zcr_ratio_thresh
                ):
                    fp += 1
                fp_total += 1

            # TP: each processed stem against baseline
            for cond, func in [
                ("eq", apply_eq),
                ("reverb", lambda a: apply_reverb(a, seed)),
                ("compression", apply_compression),
            ]:
                for inst, audio in stems_data.items():
                    sf = get_features(func(audio), SR)
                    crest_delta = sf["crest"] - med_crest_dry
                    hf_delta = sf["hf"] - med_hf_dry
                    zcr_ratio = sf["zcr"] / (med_zcr_dry + 1e-9)

                    detected = False
                    if crest_delta < -crest_thresh:
                        detected = True
                        tp_by_cond["compression"] += 1
                    elif abs(hf_delta) > hf_thresh:
                        detected = True
                        tp_by_cond["eq"] += 1
                    elif zcr_ratio > zcr_ratio_thresh:
                        detected = True
                        tp_by_cond["reverb"] += 1

                    if detected:
                        tp += 1
                    tp_total += 1

    fp_pct = 100.0 * fp / fp_total if fp_total else 0
    tp_pct = 100.0 * tp / tp_total if tp_total else 0
    return {"tp": tp_pct, "fp": fp_pct, "tp_by_cond": tp_by_cond}


if __name__ == "__main__":
    print("crest_thresh hf_thresh zcr_ratio | TP%   FP%   | eq rev comp")
    best = None
    for ct in [1.5, 2.0, 2.5, 3.0, 4.0, 5.0]:
        for ht in [5.0, 10.0, 15.0, 20.0, 25.0]:
            for zt in [1.5, 2.0, 2.5, 3.0, 4.0]:
                r = run_threshold(ct, ht, zt)
                ok = r["tp"] >= 80 and r["fp"] <= 15
                flag = "  OK" if ok else ""
                if ok:
                    if best is None or r["tp"] > best["tp"] or (
                        r["tp"] == best["tp"] and r["fp"] < best["fp"]
                    ):
                        best = {
                            "ct": ct,
                            "ht": ht,
                            "zt": zt,
                            "tp": r["tp"],
                            "fp": r["fp"],
                        }
                print(f"{ct:>12.1f} {ht:>10.1f} {zt:>10.1f} | {r['tp']:5.1f} {r['fp']:5.1f} | {r['tp_by_cond']['eq']:>3d} {r['tp_by_cond']['reverb']:>3d} {r['tp_by_cond']['compression']:>3d}{flag}")

    if best:
        print(f"\nBEST: crest={best['ct']}, hf={best['ht']}, zcr={best['zt']}  TP={best['tp']:.1f}% FP={best['fp']:.1f}%")
    else:
        print("\nNO THRESHOLD COMBINATION MEETS TARGETS")
