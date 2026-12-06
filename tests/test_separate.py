"""Deterministic tests for R-013 separation (mixer/separate.py).

Tiny scale on purpose: 2.0 s @ 16 kHz, seeds 0-2, six synthetic stems from
:func:`mixer.synth.generate_session`, mixture = sum of the mono (ch 0) stems.

Honesty: these are *synthetic labelled* mixtures. Passing here says nothing
about real free-licence songs, which remain open per docs/DECISIONS.md.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from mixer.separate import (
    DEFAULT_SIGMA_OCTAVES,
    METHOD,
    istft,
    log_frequency_filterbank,
    separate_mixture,
    si_sdr,
    stft,
    tag_separated,
)
from mixer.loader import load_stem
from mixer.synth import INSTRUMENTS, generate_session

SR = 16000
DURATION = 2.0
SEEDS = (0, 1, 2)
N_STEMS = len(INSTRUMENTS)  # 6


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def _session(seed, tmp_path):
    """Generate a session; return (stems float64 (6, N), mixture (N,))."""
    generate_session(seed=seed, out_dir=tmp_path / f"s{seed}", sr=SR,
                     duration=DURATION)
    rows = []
    for name in INSTRUMENTS:
        data = load_stem(tmp_path / f"s{seed}" / f"{name}.wav", target_sr=SR)
        assert data.sample_rate == SR
        audio = np.asarray(data.audio, dtype=np.float64)
        rows.append(audio[:, 0] if audio.ndim == 2 else audio)
    stems = np.stack(rows)
    return stems, stems.sum(axis=0)


@pytest.fixture(scope="module")
def sessions(tmp_path_factory):
    base = tmp_path_factory.mktemp("r013")
    return {s: _session(s, base) for s in SEEDS}


# --------------------------------------------------------------------------- #
# STFT / iSTFT
# --------------------------------------------------------------------------- #
def test_stft_roundtrip_is_exact_with_raw_overlap_add():
    """Raw OLA (no window-norm division) must invert the Hann STFT to ~1e-12."""
    rng = np.random.default_rng(1234)
    x = rng.standard_normal(4000)
    y = istft(stft(x, n_fft=512), n_fft=512, length=x.size)
    assert y.shape == x.shape
    assert np.max(np.abs(x - y)) < 1e-12


def test_stft_roundtrip_float32_input():
    rng = np.random.default_rng(7)
    x = rng.standard_normal(2048).astype(np.float32)
    y = istft(stft(x, n_fft=512), n_fft=512, length=x.size)
    assert np.max(np.abs(x - y)) < 1e-9


# --------------------------------------------------------------------------- #
# SI-SDR correctness
# --------------------------------------------------------------------------- #
def test_si_sdr_perfect_is_large_and_scale_invariant():
    rng = np.random.default_rng(0)
    ref = rng.standard_normal(8000)
    perfect = si_sdr(ref, ref)
    assert perfect == math.inf  # exactly zero residual -> +inf
    for g in (0.5, 2.0, -3.0, 1e-3):
        assert si_sdr(g * ref, ref) == math.inf  # scale-invariant
    # a nonzero, non-collinear perturbation is finite and large
    tiny = si_sdr(ref + 1e-9 * np.roll(ref, 1), ref)
    assert 100.0 < tiny < math.inf
    # silence as estimate -> -inf; zero reference -> ValueError (documented)
    assert si_sdr(np.zeros_like(ref), ref) == -math.inf
    with pytest.raises(ValueError):
        si_sdr(ref, np.zeros_like(ref))


def test_si_sdr_noise_is_negative_and_monotone():
    rng = np.random.default_rng(1)
    ref = rng.standard_normal(8000)
    noise = rng.standard_normal(8000)
    near = si_sdr(ref + 1e-3 * noise, ref)
    far = si_sdr(noise, ref)
    assert near > 40.0 > far


def test_si_sdr_shape_errors():
    with pytest.raises(ValueError):
        si_sdr(np.zeros(4), np.zeros(5))
    with pytest.raises(ValueError):
        si_sdr(np.array([[1.0, 2.0]]), np.zeros(2))
    with pytest.raises(ValueError):
        si_sdr(np.array([1.0, np.nan]), np.zeros(2))


# --------------------------------------------------------------------------- #
# Filterbank
# --------------------------------------------------------------------------- #
def test_filterbank_is_partition_of_unity():
    fb = log_frequency_filterbank(N_STEMS, SR)
    assert fb.shape == (N_STEMS, 513)
    assert np.all(fb >= -1e-15)
    assert np.allclose(fb.sum(axis=0), 1.0, atol=1e-12)  # incl. the DC bin
    # deterministic: identical on a second call
    assert np.array_equal(fb, log_frequency_filterbank(N_STEMS, SR))
    assert DEFAULT_SIGMA_OCTAVES == 0.7


def test_filterbank_centres_are_geometric():
    fb = log_frequency_filterbank(N_STEMS, SR)
    pos = np.fft.rfftfreq(1024, d=1.0 / SR)[1:]  # skip DC (assigned to band 0)
    peaks = np.array([pos[np.argmax(row[1:])] for row in fb])
    assert np.all(np.diff(peaks) > 0)
    ratios = peaks[1:] / peaks[:-1]
    assert np.allclose(ratios, ratios[0], rtol=0.35)
    assert np.all(ratios > 1.0)


# --------------------------------------------------------------------------- #
# separate_mixture: shape / finiteness / determinism
# --------------------------------------------------------------------------- #
def test_shapes_and_finiteness(sessions):
    stems, mix = sessions[0]
    res = separate_mixture(mix, sr=SR, n_stems=N_STEMS)
    est = res["estimates"]
    assert est.shape == (N_STEMS, mix.size)
    assert est.dtype == np.float32
    assert np.all(np.isfinite(est))
    for row in est:
        assert np.max(np.abs(row)) > 0.0
    # sum of the estimates reconstructs the mixture (partition of unity)
    assert np.max(np.abs(est.astype(np.float64).sum(axis=0) - mix)) < 1e-3


def test_deterministic_two_runs_identical(sessions):
    stems, mix = sessions[1]
    a = separate_mixture(mix, sr=SR, n_stems=N_STEMS)["estimates"]
    b = separate_mixture(mix, sr=SR, n_stems=N_STEMS)["estimates"]
    assert np.array_equal(a, b)


def test_labelling_fields(sessions):
    stems, mix = sessions[0]
    res = separate_mixture(mix, sr=SR, n_stems=N_STEMS, references=list(stems))
    assert res["kind"] == "separated"
    assert res["label"] == "separated"
    assert res["method"] == METHOD
    assert res["sample_rate"] == SR
    assert res["n_stems"] == N_STEMS
    assert len(res["si_sdr_db"]) == N_STEMS
    assert isinstance(res["mean_si_sdr_db"], float)
    assert res["matched_reference"] is not None

    entry = tag_separated(res["estimates"], SR, references=list(stems))
    assert entry["label"] == "separated"
    assert entry["si_sdr_db"] is not None


# --------------------------------------------------------------------------- #
# Error handling
# --------------------------------------------------------------------------- #
def test_value_errors(sessions):
    stems, mix = sessions[0]
    with pytest.raises(ValueError):
        separate_mixture(mix, sr=SR, n_stems=0)
    with pytest.raises(ValueError):
        separate_mixture(mix, sr=SR, n_stems=6.5)
    with pytest.raises(ValueError):
        separate_mixture(mix, sr=0, n_stems=6)
    with pytest.raises(ValueError):
        separate_mixture(np.zeros(100), sr=SR, n_stems=6)  # shorter than n_fft
    with pytest.raises(ValueError):
        separate_mixture(np.full(4096, np.nan), sr=SR, n_stems=6)
    with pytest.raises(ValueError):
        separate_mixture(mix, sr=SR, n_stems=6, references=list(stems[:3]))
    with pytest.raises(ValueError):
        separate_mixture(mix, sr=SR, n_stems=6, references=list(stems[:5]) + [stems[0][:-1]])
    # n_stems != 6 must work for at least one other count
    assert separate_mixture(mix, sr=SR, n_stems=3)["estimates"].shape[0] == 3


def test_short_input_below_n_fft_reports_samples():
    with pytest.raises(ValueError) as e:
        separate_mixture(np.zeros(512), sr=SR, n_stems=6)
    assert "too short" in str(e.value)


# --------------------------------------------------------------------------- #
# Quality vs the mixture-as-estimate baseline
# --------------------------------------------------------------------------- #
def _best_permutation_si_sdr(estimates, references):
    """Brute-force 6! assignment maximising the sum of per-stem SI-SDR."""
    n = estimates.shape[0]
    best, best_perm = -math.inf, None
    for perm in itertools.permutations(range(n)):
        total = 0.0
        for est_idx, ref_idx in enumerate(perm):
            total += si_sdr(estimates[est_idx], references[ref_idx])
        if total > best:
            best, best_perm = total, perm
    return best / n, best_perm


def test_separated_beats_mixture_baseline_for_majority_of_stems(sessions):
    """Reported honestly: we only assert the majority-of-stems win we measure."""
    report = {}
    for seed in SEEDS:
        stems, mix = sessions[seed]
        est = separate_mixture(mix, sr=SR, n_stems=N_STEMS)["estimates"].astype(np.float64)
        _, perm = _best_permutation_si_sdr(est, list(stems))
        sep = np.array([si_sdr(est[i], stems[perm[i]]) for i in range(N_STEMS)])
        base = np.array([si_sdr(mix, stems[j]) for j in range(N_STEMS)])
        report[seed] = (sep, base, perm)
        wins = int(np.sum(sep > base))
        print(f"\nseed {seed}: perm={perm}")
        est_of_ref = {ref: i for i, ref in enumerate(perm)}
        for j, name in enumerate(INSTRUMENTS):
            print(f"  {name:11s} sep={sep[est_of_ref[j]]:+7.2f} dB"
                  f"  mixture-baseline={base[j]:+7.2f} dB")
        print(f"  mean sep={sep.mean():+6.2f} dB  mean baseline={base.mean():+6.2f} dB"
              f"  wins={wins}/{N_STEMS}")
        assert wins * 2 > N_STEMS, (
            f"seed {seed}: separation won only {wins}/{N_STEMS} stems "
            f"(mean sep {sep.mean():.2f} dB vs baseline {base.mean():.2f} dB)")

    mean_sep = np.mean([r[0].mean() for r in report.values()])
    mean_base = np.mean([r[1].mean() for r in report.values()])
    print(f"\nMEAN over seeds {SEEDS}: separated {mean_sep:+.2f} dB, "
          f"mixture baseline {mean_base:+.2f} dB, delta {mean_sep - mean_base:+.2f} dB")
