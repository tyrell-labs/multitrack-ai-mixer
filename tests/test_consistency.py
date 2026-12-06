"""test_consistency.py - R-025 album consistency report.

Plain script: python3 tests/test_consistency.py exits 0 and prints PASS.
Also runnable under pytest. Test scale: 3 synthetic songs, 5 s @ 22050 Hz,
deterministic numpy sines (220 Hz quiet, 440 Hz mid, 880 Hz loud).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mixer.consistency import album_consistency_report, song_descriptors

SR = 22050
DURATION = 5.0
SONGS = {"quiet_220hz": (220.0, 0.05), "mid_440hz": (440.0, 0.25), "loud_880hz": (880.0, 0.7)}


def make_song(freq, level):
    t = np.arange(int(SR * DURATION)) / SR
    return level * np.sin(2 * np.pi * freq * t)


def _run_checks():
    songs = {name: make_song(f, a) for name, (f, a) in SONGS.items()}
    report = album_consistency_report(songs, SR)

    for name, desc in report["per_song"].items():
        assert set(desc) == {"loudness_db", "spectral_centroid_hz", "tonal_tilt"}, desc
        for v in desc.values():
            assert isinstance(v, float) and math.isfinite(v), (name, desc)
        assert 0.0 <= desc["spectral_centroid_hz"] <= SR / 2
        print("  %s: loudness=%.3f dB centroid=%.3f Hz tilt=%.3f dB" % (name, desc['loudness_db'], desc['spectral_centroid_hz'], desc['tonal_tilt']))

    names = list(SONGS)
    loud = [report["per_song"][n]["loudness_db"] for n in names]
    assert loud[0] < loud[1] < loud[2], loud
    for a, b in zip(loud, loud[1:]):
        assert math.isclose(b - a, 20 * math.log10(SONGS[names[loud.index(b)]][1] / SONGS[names[loud.index(a)]][1]), abs_tol=1e-6)
    assert report["loudness_spread_db"] > 0
    assert math.isclose(report["loudness_spread_db"], max(loud) - min(loud), abs_tol=1e-6)
    assert math.isfinite(report["loudness_std_db"]) and report["loudness_std_db"] > 0

    dists = report["tonal_distances"]
    assert len(dists) == 3, dists
    for k, v in dists.items():
        assert "|" in k and math.isfinite(v) and v >= 0, (k, v)
    assert report["mean_tonal_distance"] >= 0
    assert math.isclose(report["mean_tonal_distance"], sum(dists.values()) / len(dists), abs_tol=1e-6)
    json.dumps(report)

    s = make_song(440.0, 0.25)
    d_mono = song_descriptors(s, SR)
    d_stereo = song_descriptors(np.stack([s, s], axis=1), SR)
    d_doubled = song_descriptors(2 * s, SR)
    for key in d_mono:
        assert math.isclose(d_stereo[key], d_doubled[key], abs_tol=1e-3), key

    single = album_consistency_report({"only": s}, SR)
    assert single["loudness_spread_db"] == 0.0
    assert single["loudness_std_db"] == 0.0
    assert single["tonal_distances"] == {}
    assert single["mean_tonal_distance"] == 0.0
    json.dumps(single)

    sil = song_descriptors(np.zeros(1024), SR)
    assert all(v == 0.0 or v == -240.0 for v in sil.values())
    try:
        song_descriptors(np.zeros((10, 3)), SR)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for (10, 3) input")
    return report


def test_consistency_report():
    _run_checks()


if __name__ == "__main__":
    report = _run_checks()
    print("spread=%.3f dB std=%.3f dB mean_tonal=%.4f distances=%s" % (report["loudness_spread_db"], report["loudness_std_db"], report["mean_tonal_distance"], {k: round(v, 4) for k, v in report["tonal_distances"].items()}))
    print("PASS")
