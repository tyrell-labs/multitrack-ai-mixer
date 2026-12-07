"""test_enhance.py — restoration prototype (R-032 + R-034).

Scale: 5 s at 22050 Hz. Clean stems come from mixer.synth seed 42;
degradation is applied in-test by ``degrade`` below (deterministic:
low-pass at 4.5 kHz + white noise at -15 dB RMS + 50 Hz hum at 0.04).

R-032 done-when: for each of >=3 stems, restore, and assert spectral
distance (mean log-magnitude FFT distance, see ``spectral_distance``)
and SNR-to-clean improve vs the untouched degraded signal on >=80% of
stems. A per-stem metrics table is printed for the report.
R-034 done-when: pitch within 10 cents, onset within 10 ms, no new
notes (via mixer.guard.fidelity_guard).

Determinism: same seed -> byte-identical metrics on re-run (asserted).
"""
import math
import os
import tempfile

import numpy as np
import pytest

from mixer.enhance import restore_track
from mixer.guard import fidelity_guard, level_match_pair
from mixer.loader import load_stem
from mixer.synth import generate_session

SR = 22050
DURATION = 5.0
SEED = 42
DEG_SEED = 99
FC = 4500.0          # low-pass corner (4th-order Butterworth-lite)
NOISE_DB = -15.0     # additive white noise, dB relative to stem RMS
HUM_AMP = 0.04       # 50 Hz hum, absolute amplitude


def degrade(x, sr):
    """Low-pass + additive noise + 50 Hz hum. Deterministic, numpy only."""
    x = np.asarray(x, dtype=np.float64)
    mono = x.mean(axis=1) if x.ndim == 2 else x.copy()
    n = len(mono)
    t = np.arange(n) / float(sr)
    spec = np.fft.rfft(mono)
    freqs = np.fft.rfftfreq(n, 1.0 / float(sr))
    h = 1.0 / np.sqrt(1.0 + (freqs / FC) ** 4)
    y = np.fft.irfft(spec * h, n=n)
    rms = float(np.sqrt(np.mean(mono ** 2)))
    rng = np.random.default_rng(DEG_SEED)
    y = y + rng.standard_normal(n) * (rms * 10 ** (NOISE_DB / 20.0))
    y = y + HUM_AMP * np.sin(2.0 * np.pi * 50.0 * t)
    return y


def snr_db(clean, est):
    """SNR of ``est`` against ``clean`` (dB). Scale-invariant optimal gain? No:
    plain sample-by-sample error (the R-032 done-when wording)."""
    c = np.asarray(clean, dtype=np.float64)
    e = np.asarray(est, dtype=np.float64)
    n = int(min(len(c), len(e)))
    c, e = c[:n], e[:n]
    sig = float(np.sum(c * c))
    err = float(np.sum((e - c) ** 2))
    return 10.0 * math.log10(sig / max(err, 1e-20))


def spectral_distance(a, b):
    """Mean |log|FFT| difference| over the whole clip (Hann-windowed)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    n = int(min(len(a), len(b)))
    if n < 16:
        return float("inf")
    A = np.abs(np.fft.rfft(a[:n] * np.hanning(n)))
    B = np.abs(np.fft.rfft(b[:n] * np.hanning(n)))
    eps = max(float(A.max()), float(B.max()), 1e-12) * 1e-6
    return float(np.mean(np.abs(np.log(A + eps) - np.log(B + eps))))


@pytest.fixture(scope="module")
def stems():
    with tempfile.TemporaryDirectory() as tmp:
        meta = generate_session(SEED, tmp, sr=SR, duration=DURATION)
        out = {}
        for s in meta["stems"]:
            stem = load_stem(os.path.join(tmp, s["filename"]), target_sr=SR)
            audio = np.asarray(stem.audio, dtype=np.float64)
            out[s["instrument"]] = audio.mean(axis=1) if audio.ndim == 2 else audio
        return out


def _metrics(clean, degraded, restored):
    return {
        "snr_deg": snr_db(clean, degraded),
        "snr_rest": snr_db(clean, restored),
        "dist_deg": spectral_distance(clean, degraded),
        "dist_rest": spectral_distance(clean, restored),
    }


def test_restore_improves_snr_and_distance(stems):
    """R-032 done-when: both metrics improve on >=80% of stems."""
    results = {}
    for name, clean in stems.items():
        degraded = degrade(clean, SR)
        restored = np.asarray(restore_track(degraded, SR), dtype=np.float64)
        results[name] = _metrics(clean, degraded, restored)
        # Guard rails: finite, no clipping.
        assert np.all(np.isfinite(restored))
        assert float(np.max(np.abs(restored))) <= 0.99 + 1e-6
    print("\nR-032 per-stem metrics (degraded vs restored):")
    print(f"{'stem':12s} {'SNR_deg':>8s} {'SNR_rest':>8s} {'dSNR':>7s} "
          f"{'dist_deg':>9s} {'dist_rest':>9s} {'dDist':>7s}  both")
    both = 0
    for name, m in results.items():
        dsnr = m["snr_rest"] - m["snr_deg"]
        ddist = m["dist_rest"] - m["dist_deg"]
        ok = bool(dsnr > 0.0 and ddist < 0.0)
        both += ok
        print(f"{name:12s} {m['snr_deg']:8.2f} {m['snr_rest']:8.2f} {dsnr:+7.2f} "
              f"{m['dist_deg']:9.4f} {m['dist_rest']:9.4f} {ddist:+7.4f}  {ok}")
    counted = len(results)
    assert counted >= 3, f"need >=3 stems, got {counted}"
    assert both / counted >= 0.80, (
        f"both-metrics improvement on {both}/{counted} stems (<80%)")


def test_fidelity_guard_limits(stems):
    """R-034 done-when: pitch <=10 cents, onset <=10 ms, no new notes."""
    print("\nR-034 per-stem guard (pitch_cents, onset_ms, new_note_frames):")
    for name, clean in stems.items():
        degraded = degrade(clean, SR)
        restored = np.asarray(restore_track(degraded, SR), dtype=np.float64)
        guard = fidelity_guard(clean, restored, SR)
        print(f"{name:12s} {guard['pitch_cents']:+7.2f} cents  "
              f"{guard['onset_ms']:6.2f} ms  new_frames={guard['new_note_frames']}  "
              f"ok={guard['ok']}")
        assert guard["pitch_ok"], (name, guard)
        assert guard["onset_ok"], (name, guard)
        assert guard["new_note_ok"], (name, guard)


def test_restore_is_deterministic_and_level_matched_ab(stems):
    """Determinism + R-034 level-matched A/B helper (within 0.5)."""
    name = "keys"
    clean = stems[name]
    degraded = degrade(clean, SR)
    r1 = restore_track(degraded, SR)
    r2 = restore_track(degraded, SR)
    np.testing.assert_allclose(r1, r2, rtol=0.0, atol=0.0)
    assert r1.dtype == np.float32
    assert r1.shape == degraded.shape
    pair = level_match_pair(clean, r1, SR)
    diff_db = 20.0 * math.log10(
        pair["restored_rms_after"] / max(pair["clean_rms"], 1e-20))
    assert abs(diff_db) <= 0.5, f"A/B level mismatch {diff_db:.3f} dB"
