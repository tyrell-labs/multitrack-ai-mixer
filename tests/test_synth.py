"""test_synth.py — determinism (byte-identical), labels, 30-session timing."""
import hashlib
import json
import time

from mixer.synth import INSTRUMENTS, generate_session


def _tree_hashes(out_dir):
    h = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            h[str(p.relative_to(out_dir))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return h


def test_determinism_byte_identical(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    generate_session(7, a)
    generate_session(7, b)
    assert _tree_hashes(a) == _tree_hashes(b)


def test_labels_present_and_manifest_schema(tmp_path):
    out = tmp_path / "s"
    m = generate_session(3, out)
    assert m["seed"] == 3
    assert m["sample_rate"] == 22050
    assert m["duration"] == 8.0
    assert m["tempo_bpm"] > 0
    assert m["key"]
    assert len(m["stems"]) == 6
    labels = json.loads((out / "labels.json").read_text())
    assert set(labels) == set(INSTRUMENTS)
    for inst, lab in labels.items():
        assert lab["instrument"] == inst
        assert lab["file"]
        assert (out / lab["file"]).exists()
        assert lab["tempo_bpm"] == m["tempo_bpm"]
        assert lab["key"] == m["key"]
        assert lab["seed"] == 3
    for s in m["stems"]:
        assert s["instrument"] in INSTRUMENTS
        assert (out / s["file"]).exists()
    on_disk = json.loads((out / "manifest.json").read_text())
    assert on_disk == m


def test_custom_instruments_and_sr_duration(tmp_path):
    out = tmp_path / "s"
    m = generate_session(1, out, sr=16000, duration=4.0, instruments=["drums", "bass"])
    assert [s["instrument"] for s in m["stems"]] == ["drums", "bass"]


def test_30_sessions_under_60s(tmp_path):
    start = time.time()
    for seed in range(30):
        generate_session(seed, tmp_path / f"s{seed}")
    elapsed = time.time() - start
    assert elapsed < 60, f"30 sessions took {elapsed:.1f}s"
