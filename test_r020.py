"""R-020 reference/prompt targeting test.

Creates small test fixtures (3-5 stems @ 16 kHz, 10 seconds) and shows
before/after descriptor values to verify the targeting mechanism works.
"""
import sys
import numpy as np

sys.path.insert(0, "/work")

from mixer.targeting import target_to_reference, target_to_prompt
from mixer.descriptors import reference_descriptors


class StemData:
    def __init__(self, audio, sample_rate, channels, source_path, provenance):
        self.audio = audio
        self.sample_rate = sample_rate
        self.channels = channels
        self.source_path = source_path
        self.provenance = provenance


def make_test_stem(duration_sec: float = 10.0, sr: int = 16000, seed: int = 0):
    """Create a short synthetic stem as a StemData-like object."""
    np.random.seed(seed)
    n_samples = int(sr * duration_sec)
    t = np.arange(n_samples) / sr
    env = np.exp(-t * 0.05)
    audio = np.zeros((n_samples, 2))
    for i, freq in enumerate([200, 440, 800, 2000]):
        amp = 0.2 / (i + 1)
        audio += amp * np.sin(2 * np.pi * freq * t).reshape(-1, 1) * env.reshape(-1, 1)
    audio += 0.05 * np.random.randn(n_samples, 2)
    audio = audio / (np.max(np.abs(audio)) + 1e-6)
    return StemData(audio, sr, 2, "/tmp/test_stem", "synthetic")


def make_multi_stem(duration_sec: float = 10.0, sr: int = 16000, seed: int = 1):
    """Create a stem with more character."""
    np.random.seed(seed)
    n_samples = int(sr * duration_sec)
    t = np.arange(n_samples) / sr
    audio = np.zeros((n_samples, 2))
    audio += 0.4 * np.sin(2 * np.pi * 60 * t).reshape(-1, 1) * (np.random.rand(n_samples, 1) > 0.5)
    audio += 0.3 * np.sin(2 * np.pi * 120 * t).reshape(-1, 1) * np.sin(2 * np.pi * 0.5 * t).reshape(-1, 1)
    audio += 0.3 * np.sin(2 * np.pi * 100 * t).reshape(-1, 1) * np.sin(2 * np.pi * 5 * t).reshape(-1, 1)
    audio += 0.2 * np.sin(2 * np.pi * 440 * t).reshape(-1, 1) * np.sin(2 * np.pi * 8 * t).reshape(-1, 1)
    audio += 0.1 * np.sin(2 * np.pi * 2000 * t).reshape(-1, 1)
    audio = audio / (np.max(np.abs(audio)) + 1e-6)
    return StemData(audio, sr, 2, "/tmp/test_multi_stem", "synthetic")


def test_basic_targeting():
    print("=" * 60)
    print("R-020 Test 1: Basic targeting to reference track")
    print("=" * 60)

    stem1 = make_test_stem(10.0, 16000, seed=100)
    stem2 = make_multi_stem(10.0, 16000, seed=200)
    stem3 = make_test_stem(10.0, 16000, seed=300)
    stems = [stem1, stem2, stem3]

    # Reference: louder, brighter, more compressed, wider
    np.random.seed(123)
    n_samples = 160000
    t = np.arange(n_samples) / 16000
    env = np.exp(-t * 0.02)
    ref_audio = np.zeros((n_samples, 2))
    for i, freq in enumerate([100, 500, 2000]):
        amp = 0.3 / (i + 1)
        ref_audio += amp * np.sin(2 * np.pi * freq * t).reshape(-1, 1) * env.reshape(-1, 1)
    ref_audio += 0.1 * np.random.randn(n_samples, 2)
    ref_audio = ref_audio / (np.max(np.abs(ref_audio)) + 1e-6)

    ref_desc_raw = reference_descriptors(ref_audio, 16000)
    print(f"\nReference descriptors:")
    print(f"  Loudness:       {ref_desc_raw['loudness_lufs']:.2f} LUFS")
    print(f"  Spectral centroid: {ref_desc_raw['spectral_centroid_hz']:.0f} Hz")
    print(f"  Dynamic range:  {ref_desc_raw['dynamic_range_db']:.2f} dB")
    print(f"  Stereo width:   {ref_desc_raw['stereo_width']:.3f}")

    # Initial chains
    initial_chains = [
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
    ]

    result = target_to_reference(stems, ref_audio, 16000, initial_chains, max_steps=5, verbose=True)

    loudness_improvement = abs(result.after.loudness_lufs - ref_desc_raw['loudness_lufs']) < abs(
        result.before.loudness_lufs - ref_desc_raw['loudness_lufs'])
    centroid_improvement = abs(result.after.spectral_centroid_hz - ref_desc_raw['spectral_centroid_hz']) < abs(
        result.before.spectral_centroid_hz - ref_desc_raw['spectral_centroid_hz'])

    print(f"\n  Loudness improvement toward reference: {loudness_improvement}")
    print(f"  Centroid improvement toward reference: {centroid_improvement}")

    return loudness_improvement or centroid_improvement


def test_prompt_targeting():
    print("\n" + "=" * 60)
    print("R-020 Test 2: Prompt-based targeting")
    print("=" * 60)

    stem1 = make_test_stem(10.0, 16000, seed=100)
    stem2 = make_multi_stem(10.0, 16000, seed=200)
    stem3 = make_test_stem(10.0, 16000, seed=300)
    stems = [stem1, stem2, stem3]

    initial_chains = [
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
        {"hpf_freq_hz": 20.0, "low_shelf_gain_db": 0.0, "peak_gain_db": 0.0,
         "comp_threshold_db": -18.0, "comp_ratio": 2.0, "gain_db": 0.0},
    ]

    result = target_to_prompt(stems, "make it louder and brighter", 16000,
                              initial_chains, max_steps=3, verbose=True)

    loudness_changed = result.after.loudness_lufs != result.before.loudness_lufs
    centroid_changed = result.after.spectral_centroid_hz != result.before.spectral_centroid_hz
    print(f"\n  Loudness changed: {loudness_changed}")
    print(f"  Centroid changed: {centroid_changed}")

    return loudness_changed or centroid_changed


if __name__ == "__main__":
    success1 = test_basic_targeting()
    success2 = test_prompt_targeting()

    print("\n" + "=" * 60)
    if success1 and success2:
        print("ALL TESTS PASSED")
        sys.exit(0)
    else:
        print("SOME TESTS FAILED")
        sys.exit(1)