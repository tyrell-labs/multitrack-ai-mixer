"""test_descriptors.py — reproducibility and finite numbers."""
import math

import numpy as np
import pytest

from mixer.descriptors import reference_descriptors
from mixer.loader import StemData, load_stem
from mixer.synth import generate_session


def test_descriptors_reproducible_finite(tmp_path):
    out = tmp_path / "s"
    generate_session(5, out)
    path = out / "drums.wav"
    d1 = reference_descriptors(path)
    d2 = reference_descriptors(path)
    assert set(d1) == {
        "loudness_lufs", "spectral_centroid_hz", "crest_db", "stereo_width",
        "dynamic_range_db",
    }
    for key, v in d1.items():
        assert isinstance(v, float), key
        assert math.isfinite(v), key
        assert abs(v - d2[key]) < 1e-9, (key, v, d2[key])
    assert 0.0 <= d1["stereo_width"] <= 1.0
    assert d1["loudness_lufs"] > -70.0
    assert d1["spectral_centroid_hz"] > 0.0
    assert d1["crest_db"] >= 0.0


def test_descriptors_silent_stem_finite():
    sr = 22050
    stem = StemData(np.zeros(sr, dtype=np.float32).reshape(-1, 1), sr, 1, "<mem>", {})
    d = reference_descriptors(stem)
    for v in d.values():
        assert math.isfinite(v)


def test_spectral_centroid_sane_for_sine():
    sr = 22050
    t = np.arange(sr) / sr
    stem = StemData((0.5 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32).reshape(-1, 1),
                    sr, 1, "<mem>", {})
    d = reference_descriptors(stem)
    # pure 1 kHz tone: centroid must sit near 1 kHz, far from silence/DC.
    assert 800.0 <= d["spectral_centroid_hz"] <= 1300.0
