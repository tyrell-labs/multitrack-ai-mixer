"""test_descriptors.py — reproducibility and finite numbers.

Contract: docs/phase1-contract.md §5.
Exactly 5 keys, all Python float, all finite, bounds:
spectral_centroid_hz in [0, sr/2], crest_db >= 0, stereo_width in [0,1],
dynamic_range_db >= 0, mono stereo_width == 0.0, silence floor values.
StemData construction: StemData(audio, sample_rate, channels, source_path, provenance)
with audio float32 shape (n_samples, channels).
"""
import math

import numpy as np

from mixer.descriptors import reference_descriptors
from mixer.loader import StemData
from mixer.synth import generate_session

SR = 16000
KEYS = {"loudness_lufs", "spectral_centroid_hz", "crest_db", "stereo_width", "dynamic_range_db"}


def _check_bounds(d, sr=SR):
    assert set(d.keys()) == KEYS
    for k, v in d.items():
        assert isinstance(v, float), k
        assert math.isfinite(v), k
    assert 0.0 <= d["spectral_centroid_hz"] <= sr / 2
    assert d["crest_db"] >= 0.0
    assert 0.0 <= d["stereo_width"] <= 1.0
    assert d["dynamic_range_db"] >= 0.0


def _stem(audio, sr, channels):
    audio = np.ascontiguousarray(audio, dtype=np.float32)
    assert audio.ndim == 2 and audio.shape[1] == channels
    return StemData(audio=audio, sample_rate=sr, channels=channels, source_path="<mem>", provenance={})


def test_descriptors_reproducible_finite(tmp_path):
    out = tmp_path / "s"
    generate_session(5, out, sr=SR, duration=2.0, instruments=["drums", "bass", "keys"])
    path = out / "drums.wav"
    d1 = reference_descriptors(path)
    d2 = reference_descriptors(str(path))
    assert set(d1) == KEYS
    for k in KEYS:
        assert abs(d1[k] - d2[k]) <= 1e-6, k
    _check_bounds(d1, sr=SR)
    assert d1["stereo_width"] == 0.0  # drums is mono
    assert d1["loudness_lufs"] <= 1.0 and d1["loudness_lufs"] >= -121.0


def test_descriptors_silent_stem_finite():
    n = SR * 2
    silence = _stem(np.zeros((n, 1), dtype=np.float32), SR, 1)
    d = reference_descriptors(silence)
    _check_bounds(d, sr=SR)
    assert d["stereo_width"] == 0.0
    # Silence floor: -0.691 + 10*log10(1e-12) approx -120.69
    assert math.isclose(d["loudness_lufs"], -0.691 + 10 * math.log10(1e-12), abs_tol=1e-3)
    assert d["crest_db"] == 0.0
    assert d["dynamic_range_db"] >= 0.0


def test_spectral_centroid_sane_for_sine():
    sr = SR
    t = np.arange(sr * 2) / sr
    sine = _stem((0.5 * np.sin(2 * np.pi * 1000 * t)).reshape(-1, 1).astype(np.float32), sr, 1)
    d = reference_descriptors(sine)
    _check_bounds(d, sr=sr)
    assert 500.0 <= d["spectral_centroid_hz"] <= 1500.0
    # Reproducible via StemData as well
    d2 = reference_descriptors(sine)
    for k in KEYS:
        assert abs(d[k] - d2[k]) <= 1e-6, k


def test_stereo_width_bounds():
    sr = SR
    t = np.arange(sr * 2) / sr
    mono = (0.5 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    dual_mono = _stem(np.stack([mono, mono], axis=1), sr, 2)
    assert reference_descriptors(dual_mono)["stereo_width"] == 0.0
    anti = _stem(np.stack([mono, -mono], axis=1), sr, 2)
    d = reference_descriptors(anti)
    _check_bounds(d, sr=sr)
    assert d["stereo_width"] > 0.9  # maximally wide
