"""Diagnostic for R-040: crest factor distributions for dry/processed stems."""

import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

import numpy as np

from mixer.synth import generate_session
from mixer.loader import load_stem

SR = 22050
DURATION = 5.0
SEEDS = [42, 7, 1, 2, 3]
CONDITIONS = ["dry", "eq", "reverb", "compression"]


def crest_factor_db(audio):
    """20*log10(peak/rms).  Returns -inf when the signal is silent."""
    x = np.asarray(audio, dtype=np.float64).ravel()
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0
    if rms <= 0.0 or peak <= 0.0:
        return -float("inf")
    return 20.0 * math.log10(peak / rms)


def apply_eq(audio):
    """Bright EQ: tilt shelf (+16 dB above ~400 Hz-6 kHz), low cut (-10 dB
    below 250 Hz), presence peak (+8 dB at 3 kHz). FFT, per channel."""
    x = np.array(audio, dtype=np.float64, copy=True)
    n = len(x)
    for c in range(x.shape[1]):
        X = np.fft.rfft(x[:, c])
        f = np.fft.rfftfreq(n, d=1.0 / SR)
        lf = np.log10(np.maximum(f, 20.0))
        g = np.clip((lf - np.log10(400)) / (np.log10(6000) - np.log10(400)), 0, 1) * 16.0
        g = g - np.clip((np.log10(250) - lf) / (np.log10(250) - np.log10(40)), 0, 1) * 10.0
        g = g + 8.0 * np.exp(-0.5 * ((lf - np.log10(3000)) / 0.25) ** 2)
        x[:, c] = np.fft.irfft(X * 10 ** (g / 20.0), n=n)
    return x


def apply_reverb(audio, seed=0):
    """Reverb: convolution with decaying-noise IR, 1.2 s, tau 0.35 s,
    independent IR per channel, wet peak matched to dry peak."""
    rng = np.random.default_rng(seed)
    ir_len = int(1.2 * SR)
    t = np.arange(ir_len) / SR
    x = np.array(audio, dtype=np.float64, copy=True)
    for c in range(x.shape[1]):
        ir = rng.standard_normal(ir_len) * np.exp(-t / 0.35)
        wet = np.convolve(x[:, c], ir)[: len(x)]
        m_dry = np.max(np.abs(x[:, c]))
        m_wet = np.max(np.abs(wet))
        if m_wet > 0:
            wet = wet / m_wet * m_dry
        x[:, c] = x[:, c] + wet
    return x


def apply_compression(audio):
    """Compression: tanh soft-clip (drive 3.5) + makeup gain to 0.9 peak."""
    x = np.tanh(3.5 * np.asarray(audio, dtype=np.float64))
    m = np.max(np.abs(x))
    return x / m * 0.9 if m > 0 else x


def collect():
    """{condition: [crest_db per stem]} over 5 seeds x 6 stems."""
    out = {c: [] for c in CONDITIONS}
    stems_by_cond = {c: [] for c in CONDITIONS}
    with tempfile.TemporaryDirectory() as tmp:
        for seed in SEEDS:
            meta = generate_session(seed, tmp, sr=SR, duration=DURATION)
            for stem in meta["stems"]:
                dry = load_stem(os.path.join(tmp, stem["filename"]), target_sr=SR).audio
                variants = {
                    "dry": dry,
                    "eq": apply_eq(dry),
                    "reverb": apply_reverb(dry, seed=seed),
                    "compression": apply_compression(dry),
                }
                for cond, audio in variants.items():
                    cf = crest_factor_db(audio)
                    if not np.isfinite(cf):
                        cf = -100.0  # silent stem: treat as fully squashed
                    out[cond].append(cf)
                    stems_by_cond[cond].append((seed, stem["instrument"], cf))
    return out, stems_by_cond


def main():
    data, per_stem = collect()
    print("=== crest_factor = 20*log10(peak/rms), dB ===")
    for cond in CONDITIONS:
        v = np.array(data[cond])
        print(
            f"{cond:11s} n={v.size:3d}  min={v.min():7.2f}  "
            f"p10={np.percentile(v, 10):7.2f}  median={np.median(v):7.2f}  "
            f"p90={np.percentile(v, 90):7.2f}  max={v.max():7.2f}"
        )

    dry = np.array(data["dry"])
    proc = np.concatenate([np.array(data[c]) for c in CONDITIONS[1:]])
    print(f"\npooled dry n={dry.size}  pooled processed n={proc.size}")

    print("\n=== threshold sweep (flag processed when crest_db < t) ===")
    print("  t     dry FP        processed TP")
    for t in [2.0, 2.2, 2.4, 2.6, 2.8, 3.0, 3.2, 3.4, 3.6, 3.8, 4.0]:
        fp = float(np.mean(dry < t))
        tp = float(np.mean(proc < t))
        mark = "  <-- ok" if (tp >= 0.80 and fp <= 0.15) else ""
        print(f"{t:4.1f}   {fp:6.1%}        {tp:6.1%}{mark}")

    print("\n=== per-effect at candidate thresholds ===")
    for t in [2.8, 3.0, 3.2, 3.4]:
        row = "  ".join(f"{c}={np.mean(np.array(data[c]) < t):6.1%}" for c in CONDITIONS)
        print(f"t={t:4.1f}  {row}")

    print("\n=== dry stems with lowest crest (would be first false positives) ===")
    for seed, inst, cf in sorted(per_stem["dry"], key=lambda r: r[2])[:8]:
        print(f"  seed={seed:3d} {inst:12s} crest={cf:6.2f} dB")
    print("=== processed stems with highest crest (first misses) ===")
    for cond in CONDITIONS[1:]:
        for seed, inst, cf in sorted(per_stem[cond], key=lambda r: -r[2])[:3]:
            print(f"  {cond:10s} seed={seed:3d} {inst:12s} crest={cf:6.2f} dB")


if __name__ == "__main__":
    main()