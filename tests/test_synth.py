"""test_synth.py — determinism (byte-identical), labels, 30-session timing.

Contract: docs/phase1-contract.md §3.
Labels structure: {seed, tempo_bpm, key, sample_rate, duration, labels:[...]}
Stem filename key: stems[].filename (== stems[].path, basename wav).
"""
import hashlib
import json
import math
import time

from mixer.synth import INSTRUMENTS, generate_session

SR = 16000
DUR = 2.0
INSTR = ["drums", "bass", "keys"]


def _tree_hashes(out_dir):
    h = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            h[str(p.relative_to(out_dir))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return h


def test_determinism_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate_session(7, a, sr=SR, duration=DUR, instruments=INSTR)
    generate_session(7, b, sr=SR, duration=DUR, instruments=INSTR)
    assert _tree_hashes(a) == _tree_hashes(b)
    # Different seed should not be byte-identical (sanity, not strict)
    c = tmp_path / "c"
    generate_session(8, c, sr=SR, duration=DUR, instruments=INSTR)
    assert _tree_hashes(a) != _tree_hashes(c)


def test_labels_present_and_manifest_schema(tmp_path):
    out = tmp_path / "s"
    m = generate_session(7, out, sr=SR, duration=DUR, instruments=INSTR)
    # Manifest top-level fields
    assert m["seed"] == 7
    assert m["sample_rate"] == SR
    assert m["duration"] == DUR
    assert m["tempo_bpm"] in (90.0, 100.0, 110.0, 120.0)
    assert m["key"] in ("C", "G", "D", "A", "F")
    assert m["instruments"] == INSTR
    assert m["version"] == 1
    assert len(m["stems"]) == len(INSTR)
    # Stem entries: filename key, order, bounds
    assert [s["instrument"] for s in m["stems"]] == INSTR
    for stem in m["stems"]:
        assert stem["filename"] == f"{stem['instrument']}.wav"
        assert stem["path"] == stem["filename"]
        assert stem["sample_rate"] == SR
        assert stem["channels"] in (1, 2)
        if stem["instrument"] == "pad":
            assert stem["channels"] == 2
        else:
            assert stem["channels"] == 1
        assert math.isclose(stem["duration"], DUR, rel_tol=1e-9)
        assert 0.0 <= stem["peak"] <= 1.0
        assert (out / stem["filename"]).is_file()
    # manifest.json on disk matches returned dict
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest == m
    # labels.json structure: {seed, tempo_bpm, key, sample_rate, duration, labels:[...]}
    labels = json.loads((out / "labels.json").read_text())
    assert set(labels.keys()) == {"seed", "tempo_bpm", "key", "sample_rate", "duration", "labels"}
    assert labels["seed"] == m["seed"]
    assert labels["tempo_bpm"] == m["tempo_bpm"]
    assert labels["key"] == m["key"]
    assert labels["sample_rate"] == m["sample_rate"]
    assert labels["duration"] == m["duration"]
    assert isinstance(labels["labels"], list)
    assert len(labels["labels"]) == len(INSTR)
    assert [e["instrument"] for e in labels["labels"]] == INSTR
    for entry, stem in zip(labels["labels"], m["stems"]):
        assert set(entry.keys()) == {"instrument", "filename", "path"}
        assert entry["instrument"] == stem["instrument"]
        assert entry["filename"] == stem["filename"] == f"{stem['instrument']}.wav"
        assert entry["path"] == stem["path"]


def test_custom_instruments_and_sr_duration(tmp_path):
    out = tmp_path / "s"
    custom = ["pad", "bvox"]
    m = generate_session(3, out, sr=16000, duration=3.0, instruments=custom)
    assert m["instruments"] == custom
    assert m["sample_rate"] == 16000
    assert m["duration"] == 3.0
    assert [s["instrument"] for s in m["stems"]] == custom
    assert m["stems"][0]["channels"] == 2  # pad is stereo
    assert m["stems"][1]["channels"] == 1  # bvox mono
    labels = json.loads((out / "labels.json").read_text())
    assert [e["instrument"] for e in labels["labels"]] == custom


def test_30_sessions_under_60s(tmp_path):
    start = time.time()
    for seed in range(30):
        generate_session(seed, tmp_path / f"s{seed}", sr=SR, duration=DUR, instruments=INSTR)
    elapsed = time.time() - start
    assert elapsed < 60, f"30 sessions took {elapsed:.1f}s"
