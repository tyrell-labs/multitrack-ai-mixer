"""test_detect.py — >=85% accuracy on 30 labelled sessions (seed 0..29)."""
from mixer.detect import detect_instrument
from mixer.loader import load_stem
from mixer.synth import generate_session

MIN_ACCURACY = 0.85


def test_detect_accuracy_on_30_sessions(tmp_path):
    correct = 0
    total = 0
    per_inst = {}
    for seed in range(30):
        out = tmp_path / f"s{seed}"
        manifest = generate_session(seed, out)
        for stem in manifest["stems"]:
            label = stem["instrument"]
            pred, conf = detect_instrument(load_stem(out / stem["filename"]))
            assert 0.0 <= conf <= 1.0
            assert pred in {"drums", "bass", "keys", "pad", "guitar-lead", "bvox"}
            total += 1
            ok = pred == label
            correct += int(ok)
            per_inst.setdefault(label, [0, 0])
            per_inst[label][1] += 1
            per_inst[label][0] += int(ok)
    acc = correct / total
    print(f"\naccuracy {correct}/{total} = {acc:.3f}  per-instrument: {per_inst}")
    assert acc >= MIN_ACCURACY, f"accuracy {acc:.3f} < {MIN_ACCURACY}"
