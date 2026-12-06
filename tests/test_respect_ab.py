import json, math
from pathlib import Path
import numpy as np
import pytest
from mixer.engine import validate_chain, untouched_chain, interpolate_chain, effective_chain, apply_chain_respect, design_biquad, apply_biquad, MixerError
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer.descriptors import reference_descriptors
from mixer.ab import make_ab_pack

SR = 22050

def _session(tmp_path):
    out = tmp_path / "sess"
    generate_session(42, out, sr=SR, duration=5.0, instruments=["drums", "bass", "keys"])
    return out

def _drums(tmp_path):
    sess = _session(tmp_path)
    files = sorted(sess.rglob("*.wav"))
    drums = [f for f in files if "drum" in f.name.lower()]
    assert drums, files
    stem = load_stem(drums[0], target_sr=SR)
    return stem

def test_interpolate_midpoint():
    p = validate_chain({"hpf_freq_hz": 80, "low_shelf_gain_db": 3, "peak_freq_hz": 2000, "peak_gain_db": -2, "peak_q": 2.0, "high_shelf_gain_db": 4, "comp_threshold_db": -12, "comp_ratio": 3, "comp_attack_ms": 5, "gain_db": 6})
    u = untouched_chain(p)
    mid = interpolate_chain(u, p, 0.5)
    for k in p:
        assert abs(mid[k] - (u[k] + p[k]) / 2) < 1e-9, k
    eff = effective_chain(p, 50.0, allowed=("eq", "comp", "gain"))
    for k in p:
        assert abs(eff[k] - (u[k] + p[k]) / 2) < 1e-9, k
    with pytest.raises(MixerError):
        interpolate_chain(u, p, 1.5)
    with pytest.raises(MixerError):
        effective_chain(p, 101, allowed=("eq",))
    with pytest.raises(MixerError):
        effective_chain(p, 50, allowed=("nope",))

def test_eq_only_100(tmp_path):
    stem = _drums(tmp_path)
    audio = np.asarray(stem.audio, dtype=np.float64)[:SR] * 0.1  # slice, avoid trim
    if audio.ndim == 1:
        audio = audio[:, None]
    p = validate_chain({"comp_ratio": 3, "gain_db": 6, "peak_gain_db": 3, "low_shelf_gain_db": 2, "high_shelf_gain_db": 1})
    eff = effective_chain(p, 100.0, allowed=("eq",))
    assert eff["comp_ratio"] == 1.0
    assert eff["gain_db"] == 0.0
    out, info = apply_chain_respect(audio, SR, p, respect_pct=100.0, allowed=("eq",))
    assert info["effective_chain"]["comp_ratio"] == 1.0
    exp = np.asarray(audio, dtype=np.float64)
    if exp.ndim == 1:
        exp = exp[:, None]
    exp = apply_biquad(exp, design_biquad("highpass", eff["hpf_freq_hz"], SR))
    if eff["low_shelf_gain_db"] != 0.0:
        exp = apply_biquad(exp, design_biquad("lowshelf", eff["low_shelf_freq_hz"], SR, eff["low_shelf_gain_db"]))
    if eff["peak_gain_db"] != 0.0:
        exp = apply_biquad(exp, design_biquad("peak", eff["peak_freq_hz"], SR, eff["peak_gain_db"], eff["peak_q"]))
    if eff["high_shelf_gain_db"] != 0.0:
        exp = apply_biquad(exp, design_biquad("highshelf", eff["high_shelf_freq_hz"], SR, eff["high_shelf_gain_db"]))
    err_rms = float(np.sqrt(np.mean((out - exp) ** 2)))
    exp_rms = float(np.sqrt(np.mean(exp ** 2)))
    db = 20 * math.log10(err_rms / exp_rms) if err_rms > 0 else -float("inf")
    print(f"EQ-only residual dB: {db}")
    assert db < -60, db

def test_ab_pack_levels(tmp_path):
    sess = _session(tmp_path / "s2" if False else tmp_path)
    files = sorted(sess.rglob("*.wav"))
    assert files
    total = None
    for f in files:
        s = load_stem(f, target_sr=SR)
        a = np.asarray(s.audio, dtype=np.float64)
        if a.ndim == 1:
            a = a[:, None]
        total = a.copy() if total is None else total + a
    total = total * 0.1
    outdir = tmp_path / "ab"
    manifest = make_ab_pack(total, total * 1.5, SR, outdir)
    assert (outdir / "manifest.json").exists()
    a = load_stem(outdir / "A.wav", target_sr=SR)
    b = load_stem(outdir / "B.wav", target_sr=SR)
    la = reference_descriptors(a)["loudness_lufs"]; lb = reference_descriptors(b)["loudness_lufs"]
    diff = abs(la - lb)
    print(f"A/B loudness diff LU: {diff}")
    assert diff <= 0.5
    m = json.loads((outdir / "manifest.json").read_text())
    assert m["diff_lufs"] <= 0.5
    assert manifest["diff_lufs"] <= 0.5
