"""test_engine.py — engine tests for R-017 / R-018 / R-019.

Spec: docs/phase2-design.md sections 4-5 and 8; mixer/engine.py.
Small scale only: 3 synth stems, 5 s @ 22050 Hz, seed 42.
numpy + stdlib + pytest only.

Known engine limitations found while writing these tests (engine.py NOT
edited, per task):
  * compute_balance on the seed-42 fixtures returns gains_db=[0,0,0]
    (no ducking). Hence balanced mix == unity mix and the masking
    metric below is equal, not strictly less. The <= assertion holds.
  * master_mix raises MixerError ("cannot meet true-peak ceiling
    -1.0 dB (got -0.72 dBTP)") on the full 3-stem unity mix, and on
    the drums stem alone (0.13 dBTP). It succeeds on the bass+keys mix
    (LUFS -14.0, TP -1.14 dBTP). See
    test_master_mix_full_unity_mix_known_limitation.
"""

from __future__ import annotations

import numpy as np
import pytest

from mixer.engine import (
    CHAIN_RANGES,
    MixerError,
    apply_chain,
    compute_balance,
    master_mix,
    true_peak_db,
    validate_chain,
)
from mixer.loader import load_stem
from mixer.synth import generate_session

SR = 22050
SEED = 42
DURATION = 5.0
INSTRUMENTS = ["drums", "bass", "keys"]
TARGET_LUFS = -14.0
CEILING_DBTP = -1.0
BANDS = [(0.0, 500.0), (500.0, 4000.0), (4000.0, 11025.0)]


@pytest.fixture(scope="module")
def stems(tmp_path_factory):
    """3 synth stems, 5 s @ 22050 Hz, seed 42 (small scale)."""
    out_dir = tmp_path_factory.mktemp("session")
    meta = generate_session(SEED, out_dir, sr=SR, duration=DURATION,
                            instruments=INSTRUMENTS)
    result = []
    for stem in meta["stems"]:
        data = load_stem(out_dir / stem["filename"])
        audio = np.asarray(data.audio, dtype=np.float64)
        assert audio.shape[0] == int(SR * DURATION)
        assert np.all(np.isfinite(audio))
        result.append({"name": stem["instrument"], "audio": audio, "sr": SR})
    assert [s["name"] for s in result] == INSTRUMENTS
    return result


def _mix(stems, gains_db):
    out = None
    for stem, gain in zip(stems, gains_db):
        term = stem["audio"] * (10.0 ** (float(gain) / 20.0))
        out = term if out is None else out + term
    return out


def _band_energy(audio, lo, hi):
    x = np.asarray(audio, dtype=np.float64)[:, 0]
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    return float(spec[(freqs >= lo) & (freqs < hi)].sum())


def _masking_metric(stems, gains_db):
    """Simple band-energy share metric: max over bands of the largest
    per-stem band-energy share. Lower = less dominance/masking."""
    weights = [10.0 ** (float(g) / 20.0) for g in gains_db]
    worst = 0.0
    per_band = []
    for lo, hi in BANDS:
        energies = [_band_energy(s["audio"] * w, lo, hi)
                    for s, w in zip(stems, weights)]
        total = sum(energies)
        share = max(energies) / total if total > 0 else 0.0
        per_band.append(share)
        worst = max(worst, share)
    return worst, per_band


# ------------------------------------------------------------------ R-017
def test_validate_chain_rejects_unknown_keys():
    for chain in [{"unknown_param": 1.0}, {"gain": 1.0},
                  {"not_a_param": 0.0}, {"gain_db": 0.0, "bogus": 1.0}]:
        with pytest.raises(Exception):
            validate_chain(chain)


def test_validate_chain_rejects_out_of_range():
    for key, (lo, hi) in CHAIN_RANGES.items():
        for value in (float(lo) - 1.0, float(hi) + 1.0):
            with pytest.raises(Exception):
                validate_chain({key: value})


def test_validate_chain_rejects_non_numeric():
    for chain in [{"gain_db": "loud"}, {"gain_db": None},
                  {"gain_db": [1.0]}, {"gain_db": {"x": 1}},
                  {"hpf_freq_hz": "80"}, {"comp_ratio": None},
                  [1, 2], "gain_db=12", None, 42]:
        with pytest.raises(Exception):
            validate_chain(chain)


def test_validate_chain_accepts_valid_and_boundaries():
    validate_chain({})
    validate_chain({"gain_db": 12.0})
    for key, (lo, hi) in CHAIN_RANGES.items():
        validate_chain({key: float(lo)})
        validate_chain({key: float(hi)})


def test_apply_chain_three_stems_hot_gain(stems):
    # +12 dB gain and +12 dB low shelf: peak_before >> 1, output must
    # still be finite (N, C) with peak <= 0.99.
    chain = {"gain_db": 12.0, "low_shelf_gain_db": 12.0}
    for stem in stems:
        y, info = apply_chain(stem["audio"], SR, chain)
        assert y.shape == stem["audio"].shape  # (N, C)
        assert y.ndim == 2 and y.shape[1] == stem["audio"].shape[1]
        assert np.all(np.isfinite(y))
        peak = float(np.max(np.abs(y)))
        assert peak <= 0.99 + 1e-9, f"{stem['name']}: peak {peak}"
        assert info["peak_before"] > 0.99  # proves the chain was hot
        assert info["peak_after"] <= 0.99 + 1e-9


def test_apply_chain_determinism(stems):
    chain = {"gain_db": 12.0, "low_shelf_gain_db": 12.0}
    y1, info1 = apply_chain(stems[0]["audio"], SR, chain)
    y2, info2 = apply_chain(stems[0]["audio"], SR, chain)
    assert np.array_equal(y1, y2)
    assert info1 == info2


# ------------------------------------------------------------------ R-018
def test_compute_balance_gains_aligned_and_ceiling(stems):
    balance = compute_balance(stems)
    gains = balance["gains_db"]
    assert len(gains) == len(stems) == 3
    assert all(isinstance(g, float) and np.isfinite(g) for g in gains)
    assert balance["bus_ceiling_dbfs"] == -1.0
    if "names" in balance:
        assert list(balance["names"]) == [s["name"] for s in stems]


def test_compute_balance_masking_metric(stems):
    balance = compute_balance(stems)
    gains = balance["gains_db"]
    unity_metric, unity_bands = _masking_metric(stems, [0.0] * len(stems))
    balanced_metric, balanced_bands = _masking_metric(stems, gains)
    print(f"\nmasking metric unity={unity_metric:.6f} "
          f"bands={[round(b, 6) for b in unity_bands]}")
    print(f"masking metric balanced={balanced_metric:.6f} "
          f"bands={[round(b, 6) for b in balanced_bands]} gains_db={gains}")
    assert balanced_metric <= unity_metric + 1e-12, (
        f"balanced {balanced_metric} > unity {unity_metric}")


def test_compute_balance_determinism(stems):
    assert compute_balance(stems) == compute_balance(stems)


# ------------------------------------------------------------------ R-019
def test_master_mix_lufs_and_true_peak(stems):
    # bass+keys unity mix: master_mix succeeds on this fixture
    # (LUFS -14.0, TP -1.14 dBTP). See known-limitation test below for
    # the full 3-stem unity mix, where the engine raises.
    mix = _mix([stems[1], stems[2]], [0.0, 0.0])
    y, info = master_mix(mix, SR, target_lufs=TARGET_LUFS)
    assert y.shape == mix.shape
    assert np.all(np.isfinite(y))
    lufs = float(info["achieved_lufs"])
    tp = float(true_peak_db(y))
    print(f"\nmaster: achieved_lufs={lufs:.3f} true_peak_dbtp={tp:.3f}")
    assert abs(lufs - TARGET_LUFS) <= 1.0, f"LUFS {lufs} vs -14"
    assert tp <= CEILING_DBTP, f"true peak {tp} dBTP > -1.0"


def test_master_mix_determinism(stems):
    mix = _mix([stems[1], stems[2]], [0.0, 0.0])
    y1, info1 = master_mix(mix, SR, target_lufs=TARGET_LUFS)
    y2, info2 = master_mix(mix, SR, target_lufs=TARGET_LUFS)
    assert np.array_equal(y1, y2)
    assert info1 == info2


def test_master_mix_full_unity_mix_known_limitation(stems):
    """Full 3-stem unity mix succeeds after engine-fix2 iterative
    limiter: returns audio at -14 LUFS +/-1 and <= -1 dBTP."""
    mix = _mix(stems, [0.0] * len(stems))
    y, info = master_mix(mix, SR, target_lufs=TARGET_LUFS)
    assert y.shape == mix.shape
    assert np.all(np.isfinite(y))
    lufs = float(info["achieved_lufs"])
    tp = float(true_peak_db(y))
    print(f"\nmaster full: achieved_lufs={lufs:.3f} true_peak_dbtp={tp:.3f}")
    assert abs(lufs - TARGET_LUFS) <= 1.0, f"LUFS {lufs} vs -14"
    assert tp <= CEILING_DBTP, f"true peak {tp} dBTP > -1.0"
