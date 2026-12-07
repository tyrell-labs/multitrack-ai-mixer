"""R-040: pre-processed-track detection.

Done-when (REQUIREMENTS.md R-040): on synthetic stems with effects added,
>=80% flagged and <=15% of dry stems flagged.

Fixtures (in-memory, no downloads):
  * dry stems from mixer/synth.py (generate_session) via mixer/loader.py
  * EQ     -- FFT-domain tilt shelf + presence peak + low cut, per channel
  * reverb -- convolution with decaying-noise IR (1.2 s, tau 0.35 s),
              per-channel independent IR, wet level == dry peak
  * compression -- tanh soft-clip at drive 3.5 with makeup to 0.9 peak

Scale: 5 s @ 22050 Hz, seeds 42, 7, 1, 2, 3 (5 sessions x 6 stems =
30 dry + 90 processed per seed-set; counts printed by the test).
Runnable both as `python3 -m pytest tests/test_processed.py -q` and
`python3 tests/test_processed.py`.
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from mixer.loader import load_stem
from mixer.processed import THRESHOLD, is_processed, processed_score
from mixer.synth import generate_session

SR = 22050
DURATION = 5.0
SEEDS = [42, 7, 1, 2, 3]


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


try:
    from scipy.signal import fftconvolve as _fftconvolve
except Exception:  # scipy not available: numpy FFT convolution (mathematically equivalent)
    def _fftconvolve(a, b):
        n = len(a) + len(b) - 1
        nfft = 1 << (n - 1).bit_length()
        return np.fft.irfft(np.fft.rfft(a, nfft) * np.fft.rfft(b, nfft), nfft)[:n]


def apply_reverb(audio, seed=0):
    """Reverb: convolution with decaying-noise IR, 1.2 s, tau 0.35 s,
    independent IR per channel, wet peak matched to dry peak."""
    rng = np.random.default_rng(seed)
    ir_len = int(1.2 * SR)
    t = np.arange(ir_len) / SR
    x = np.array(audio, dtype=np.float64, copy=True)
    for c in range(x.shape[1]):
        ir = rng.standard_normal(ir_len) * np.exp(-t / 0.35)
        wet = _fftconvolve(x[:, c], ir)[: len(x)]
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


def _collect():
    """Return {(seed, instrument): {'dry': audio-or-None, ...}} plus per-seed lists."""
    results = {seed: {"dry": [], "eq": [], "reverb": [], "compression": []} for seed in SEEDS}
    with tempfile.TemporaryDirectory() as tmp:
        for seed in SEEDS:
            meta = generate_session(seed, tmp, sr=SR, duration=DURATION)
            for stem in meta["stems"]:
                audio = load_stem(os.path.join(tmp, stem["filename"]), target_sr=SR).audio
                results[seed]["dry"].append(audio)
                results[seed]["eq"].append(apply_eq(audio))
                results[seed]["reverb"].append(apply_reverb(audio, seed=seed))
                results[seed]["compression"].append(apply_compression(audio))
    return results


def evaluate():
    data = _collect()
    summary = {}
    for seed in SEEDS:
        out = {}
        for kind, audios in data[seed].items():
            flagged = sum(1 for a in audios if is_processed(a, SR))
            out[kind] = (flagged, len(audios), flagged / len(audios) if audios else 0.0)
        summary[seed] = out
        print(
            f"seed {seed}: dry FP {out['dry'][0]}/{out['dry'][1]} = {out['dry'][2]:.0%} | "
            f"eq {out['eq'][0]}/{out['eq'][1]} = {out['eq'][2]:.0%} | "
            f"reverb {out['reverb'][0]}/{out['reverb'][1]} = {out['reverb'][2]:.0%} | "
            f"compression {out['compression'][0]}/{out['compression'][1]} = {out['compression'][2]:.0%}"
        )
    # pooled
    dry_f, dry_n = 0, 0
    proc_f, proc_n = 0, 0
    per_effect = {}
    for seed in SEEDS:
        for kind in ["dry", "eq", "reverb", "compression"]:
            f, n, _ = summary[seed][kind]
            if kind == "dry":
                dry_f += f; dry_n += n
            else:
                per_effect.setdefault(kind, [0, 0])
                per_effect[kind][0] += f; per_effect[kind][1] += n
                proc_f += f; proc_n += n
    dry_rate = dry_f / dry_n
    proc_rate = proc_f / proc_n
    print(f"pooled: dry FP {dry_f}/{dry_n} = {dry_rate:.1%} | processed TP {proc_f}/{proc_n} = {proc_rate:.1%}")
    for kind, (f, n) in sorted(per_effect.items()):
        print(f"  {kind}: {f}/{n} = {f / n:.1%}")
    print(f"threshold = {THRESHOLD}")
    # score boundary sanity for one dry/processed pair per seed
    for seed in SEEDS[:2]:
        for kind in ["dry", "eq", "reverb", "compression"]:
            a = data[seed][kind][0]
            print(f"  example seed={seed} kind={kind} score={processed_score(a, SR):.3f}")
    return dry_rate, proc_rate, summary


def test_processed_detection():
    dry_rate, proc_rate, _ = evaluate()
    assert proc_rate >= 0.80, f"processed detection {proc_rate:.1%} < 80%"
    assert dry_rate <= 0.15, f"dry false-positive {dry_rate:.1%} > 15%"


def main():
    dry_rate, proc_rate, _ = evaluate()
    assert proc_rate >= 0.80, f"processed detection {proc_rate:.1%} < 80%"
    assert dry_rate <= 0.15, f"dry false-positive {dry_rate:.1%} > 15%"
    print("PASS")


if __name__ == "__main__":
    main()
