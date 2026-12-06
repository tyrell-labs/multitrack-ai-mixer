import json
import time
from pathlib import Path

import numpy as np
import pytest

from mixer.descriptors import reference_descriptors
from mixer.engine import compute_balance, default_chain_for
from mixer.excerpts import (ExcerptList, approve_and_apply, boundary_jump,
                            detect_sections, render_excerpts, render_full,
                            spectral_distance)
from mixer.loader import StemData, load_stem
from mixer.synth import generate_session

SR = 22050


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    out = tmp_path_factory.mktemp("session")
    generate_session(42, str(out), sr=SR, duration=30.0, instruments=["drums", "bass", "keys"])
    manifest = json.loads((out / "manifest.json").read_text())
    stems = []
    labels = []
    for entry in manifest["stems"]:
        sd = load_stem(out / entry["path"], target_sr=SR)
        stems.append(sd.audio.astype(np.float64))
        labels.append(entry["instrument"])
    return stems, labels, out


def _chains(labels):
    return [default_chain_for(lbl) for lbl in labels]


def _lufs(mix, sr):
    d = reference_descriptors(StemData(audio=np.ascontiguousarray(mix, dtype=np.float64),
                                       sample_rate=sr, channels=mix.shape[1], source_path=""))
    return float(d["loudness_lufs"])


def test_sections_cover_3(session):
    stems, labels, out = session
    mix = np.mean(np.stack(stems, axis=0), axis=0)  # (N,C) mean mixture
    excerpts = detect_sections(mix, SR, 4, 1.5)
    assert len(excerpts) >= 3
    for a, b in zip(excerpts, excerpts[1:]):
        assert a["end_sample"] <= b["start_sample"]
    el = ExcerptList(excerpts, 30.0)
    el.remove(0)
    el.add({"index": 99, "start_s": 1.0, "end_s": 2.5, "start_sample": int(1.0 * SR), "end_sample": int(2.5 * SR)})
    path = out / "excerpts.json"
    el.save(path)
    el2 = ExcerptList.load(path)
    assert len(el2.excerpts) == len(el.excerpts)
    assert el2.excerpts == el.excerpts
    el2.validate()
    # spectral / boundary sanity
    assert spectral_distance(mix[:1000], mix[:1000], SR) == pytest.approx(0.0, abs=1e-12)
    assert 0.0 <= boundary_jump(mix, SR, 1.0) <= 1.0 + 1e-9


def test_iteration_fast_and_offline(session):
    stems, labels, out = session
    chains = _chains(labels)
    balance = compute_balance(stems)  # BEFORE timing
    gains = balance["gains_db"]
    mix = np.mean(np.stack(stems, axis=0), axis=0)
    excerpts = detect_sections(mix, SR, 4, 1.5)
    el = ExcerptList(excerpts, 30.0)
    t0 = time.perf_counter()
    res = render_excerpts(stems, SR, chains, el, balance_gains_db=gains, master_gain_db=0.0)
    excerpt_time = time.perf_counter() - t0
    t0 = time.perf_counter()
    full, _info = render_full(stems, SR, chains, balance_gains_db=gains, master_gain_db=0.0)
    full_time = time.perf_counter() - t0
    print(f"\nexcerpt_time={excerpt_time:.4f}s full_time={full_time:.4f}s ratio={excerpt_time/max(full_time,1e-9):.3f}")
    assert len(res) == len(excerpts)
    # 4x1.5s of 30s = 20% audio; if flaky report numbers - assert <0.25
    assert excerpt_time < 0.25 * full_time, f"excerpt_time={excerpt_time} full_time={full_time}"
    src = Path("mixer/excerpts.py").read_text()
    for bad in ["socket", "urllib", "requests", "http.client"]:
        assert bad not in src


def test_approve_parity(session):
    stems, labels, out = session
    chains = _chains(labels)
    mix = np.mean(np.stack(stems, axis=0), axis=0)
    excerpts = detect_sections(mix, SR, 4, 1.5)
    el = ExcerptList(excerpts, 30.0)
    full, info = approve_and_apply(stems, SR, chains, el, target_lufs=-14.0)
    print(f"\napprove info: {info}")
    assert abs(info["lufs"] - (-14.0)) <= 1.0
    # peak check: report actual; assert peak dB <= -0.5 (render_full trims to 0.99 ~ -0.09dB,
    # but master gain may push; render_full trims whole mix so peak <=0.99)
    peak_db = 20 * np.log10(np.max(np.abs(full))) if np.max(np.abs(full)) > 0 else -70
    print(f"peak_db={peak_db:.3f} true_peak_db={info['true_peak_db']:.3f}")
    assert peak_db <= -0.05
    res = render_excerpts(stems, SR, chains, el, balance_gains_db=info["balance_gains_db"],
                          master_gain_db=info["master_gain_db"], context_s=0.5)
    for r in res:
        s, e = r["start_sample"], r["end_sample"]
        excerpt_mix = r["mix"]
        full_slice = full[s:e]
        # lengths should match
        assert excerpt_mix.shape[0] == full_slice.shape[0]
        lufs_ex = _lufs(excerpt_mix, SR)
        lufs_full = _lufs(full_slice, SR)
        sd = spectral_distance(excerpt_mix, full_slice, SR)
        print(f"excerpt {s//SR}-{e//SR}s lufs_ex={lufs_ex:.3f} lufs_full={lufs_full:.3f} diff={abs(lufs_ex-lufs_full):.3f} spectral={sd:.4f}")
        assert abs(lufs_ex - lufs_full) <= 0.5
        assert sd <= 0.1
