"""Tests for R-020 spectral centroid targeting (mixer/targeting.py)."""
import numpy as np
import pytest
from pathlib import Path

from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer.descriptors import reference_descriptors
from mixer.engine import default_chain_for, apply_chain
from mixer.targeting import Adjustment, TargetDescriptor, target_to_reference

SR = 22050
DURATION = 5.0
SEED = 42


def _default_chain(stems, sample_rate):
    return [default_chain_for(s) for s in ["drums", "bass", "keys"]]


def _render_mix(stems, chains, sample_rate):
    processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, chains)]
    mixed = np.zeros_like(processed[0][0], dtype=np.float64)
    for p in processed:
        mixed += p[0]
    return mixed / len(stems)


def test_spectral_centroid_targeting_increases():
    """A higher reference centroid should raise the mix centroid after targeting."""
    tmp = Path(__file__).parent / "fixtures" / "targeting_tmp"
    tmp.mkdir(parents=True, exist_ok=True)

    manifest = generate_session(SEED, tmp, sr=SR, duration=DURATION,
                                instruments=["drums", "bass", "keys"])
    stems = [load_stem(tmp / s["filename"]) for s in manifest["stems"]]
    sample_rate = stems[0].sample_rate

    current_chains = _default_chain(stems, sample_rate)

    # Before mix: all chains = engine defaults
    before_mix = _render_mix(stems, current_chains, sample_rate)
    before_desc = reference_descriptors(mixer.targeting._stem_from_audio(before_mix, sample_rate))

    # Reference: brighter mix (high shelf boost on drums) -> higher centroid
    ref_chain = dict(current_chains[0])
    ref_chain["high_shelf_gain_db"] = +6.0
    ref_audio, _ = apply_chain(stems[0].audio, sample_rate, ref_chain)
    ref_desc = reference_descriptors(mixer.targeting._stem_from_audio(ref_audio, sample_rate))

    target = TargetDescriptor(
        loudness_lufs=before_desc["loudness_lufs"],
        spectral_centroid_hz=ref_desc["spectral_centroid_hz"],
        dynamic_range_db=before_desc["dynamic_range_db"],
        stereo_width=before_desc["stereo_width"],
    )

    result = target_to_reference(stems, current_chains, target, sample_rate, max_steps=5)

    assert result.after.spectral_centroid_hz >= result.before.spectral_centroid_hz + 100.0, (
        f"centroid {result.before.spectral_centroid_hz:.1f} Hz -> "
        f"{result.after.spectral_centroid_hz:.1f} Hz (target {target.spectral_centroid_hz:.1f} Hz)"
    )


def test_adjustment_to_chain_updates_maps_to_high_shelf():
    """Adjustment.to_chain_updates() maps spectral_centroid_hz to high_shelf_gain_db."""
    adj = Adjustment(
        track_index=0,
        track_name="drums",
        descriptor="spectral_centroid_hz",
        before=1000.0,
        after=1200.0,
        adjustment_db=6.0,
    )
    updates = adj.to_chain_updates()
    assert "high_shelf_gain_db" in updates
    assert "peak_gain_db" not in updates
