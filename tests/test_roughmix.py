"""Tests for mixer/roughmix.py (R-039). Plain script + pytest compatible.

Deterministic numpy sine/burst stems with distinct frequencies (not
mixer/synth.py, to keep the pan-law inversion under test exact and
independent of synth's note envelopes). Seed 42, 3 stems, 5 s @ 22050 Hz.

Rough mix built with known gains [-3, +2, 0] dB and pans [-0.5, 0.3, 0.0]
using the exact constant-power pan law from mixer/edits.py:
    angle = (pan + 1) * pi / 4;  L *= cos(angle);  R *= sin(angle)
    gain factor = 10 ** (gain_db / 20)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mixer.roughmix import blend_toward_rough, estimate_levels_pans

SR = 22050
DUR = 5.0
SEED = 42


def _make_stems():
    rng = np.random.default_rng(SEED)
    n = int(SR * DUR)
    t = np.arange(n, dtype=np.float64) / SR
    # Distinct frequencies, deterministic; light deterministic amplitude
    # modulation keeps stems non-degenerate while staying decorrelated.
    freqs = [110.0, 220.0, 440.0]
    stems = {}
    for i, f in enumerate(freqs):
        env = 0.75 + 0.25 * np.sin(2 * np.pi * 0.5 * t + i)
        mono = 0.5 * env * np.sin(2 * np.pi * f * t)
        # Burst pattern via a seeded gate (deterministic given the seed).
        gate = (rng.random(n) > 0.1).astype(np.float64)
        mono = mono * gate
        # Stereo stems: slight L/R difference so per-channel regression is
        # well conditioned (a pure mono stem duplicated to L=R would make
        # only gL+gR identifiable per stem). Small decorrelation via phase.
        left = mono * np.cos(0.0) + 0.05 * np.sin(2 * np.pi * f * t)
        right = mono * np.cos(0.0) + 0.05 * np.cos(2 * np.pi * f * t)
        stems[f"stem_{i}"] = np.stack([left, right], axis=1)
    return stems


def _apply_gain_pan(audio, gain_db, pan):
    # Exact law from mixer/edits.py (_apply_gain + _apply_pan).
    out = audio * (10.0 ** (gain_db / 20.0))
    pan = max(-1.0, min(1.0, pan))
    angle = (pan + 1.0) * math.pi / 4.0
    left = math.cos(angle)
    right = math.sin(angle)
    return np.stack([out[:, 0] * left, out[:, 1] * right], axis=1)


def test_roughmix():
    stems = _make_stems()
    true_gains = [-3.0, 2.0, 0.0]
    true_pans = [-0.5, 0.3, 0.0]
    ids = [f"stem_{i}" for i in range(3)]

    rough = np.zeros_like(next(iter(stems.values())))
    for tid, g, p in zip(ids, true_gains, true_pans):
        rough = rough + _apply_gain_pan(stems[tid], g, p)

    est = estimate_levels_pans(stems, rough, SR)
    assert [e["track_id"] for e in est] == ids, est
    gain_errs = []
    pan_errs = []
    for e, g, p in zip(est, true_gains, true_pans):
        ge = abs(e["gain_db"] - g)
        pe = abs(e["pan"] - p)
        gain_errs.append(ge)
        pan_errs.append(pe)
        assert ge <= 1.5, f"gain error {ge} dB > 1.5 for {e['track_id']}: est {e}"
        assert pe <= 0.10, f"pan error {pe} > 0.10 for {e['track_id']}: est {e}"
    print(f"gain errors (dB): {[round(x, 6) for x in gain_errs]} (tol 1.5)")
    print(f"pan errors: {[round(x, 6) for x in pan_errs]} (tol 0.10)")
    for tid, e in zip(ids, est):
        print(f"  {tid}: gain_db={e['gain_db']:.4f} pan={e['pan']:.4f}")

    # Blend: unity sum is the baseline (no gain/pan).
    unity = sum(stems[tid] for tid in ids)
    blended = blend_toward_rough(unity, rough, 1.0)

    def rms(x):
        return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))

    d_blend = rms(blended - rough)
    d_unity = rms(unity - rough)
    print(f"RMS distance blend(w=1.0) vs rough: {d_blend:.6f}")
    print(f"RMS distance unity sum vs rough: {d_unity:.6f}")
    assert d_blend < d_unity, f"blend distance {d_blend} not < unity {d_unity}"

    # Halfway blend.
    a = unity
    b = rough
    half = blend_toward_rough(a, b, 0.5)
    diff = float(np.max(np.abs(half - 0.5 * (a + b))))
    print(f"halfway blend max abs diff: {diff:.3e} (tol 1e-9)")
    assert diff < 1e-9, f"halfway diff {diff} >= 1e-9"


if __name__ == "__main__":
    test_roughmix()
    print("PASS")
