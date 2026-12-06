import tempfile, json
from pathlib import Path
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer.detect import _features, detect_instrument

with tempfile.TemporaryDirectory() as td:
    out = Path(td)/"s0"
    manifest = generate_session(0, out, sr=16000, duration=2.0)
    print("manifest:", manifest)
    print(list(out.iterdir()))
    labels = json.loads((out/"labels.json").read_text()) if (out/"labels.json").exists() else None
    print("labels:", labels)
    for stem_path in sorted(out.rglob("*.wav")):
        stem = load_stem(stem_path, target_sr=16000)
        f = _features(stem)
        pred, conf = detect_instrument(stem)
        print(stem_path.name, "shape", stem.audio.shape, "pred", pred, f"conf={conf:.2f}")
        print(" ", {k: round(float(v),4) for k,v in f.items()})
