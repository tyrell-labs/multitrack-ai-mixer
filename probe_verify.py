import json
import time
import numpy as np
from pathlib import Path
import sys

from mixer.descriptors import reference_descriptors
from mixer.engine import compute_balance, default_chain_for
from mixer.excerpts import (ExcerptList, approve_and_apply, detect_sections,
                            render_excerpts, render_full, spectral_distance)
from mixer.loader import StemData, load_stem
from mixer.synth import generate_session

SR = 22050

# Generate a test session
import tempfile
out = Path(tempfile.mkdtemp(prefix="verify_"))
generate_session(42, str(out), sr=SR, duration=30.0, instruments=["drums", "bass", "keys"])
manifest = json.loads((out / "manifest.json").read_text())
stems = []
labels = []
for entry in manifest["stems"]:
    sd = load_stem(out / entry["path"], target_sr=SR)
    stems.append(sd.audio.astype(np.float64))
    labels.append(entry["instrument"])

mix = np.mean(np.stack(stems, axis=0), axis=0)
chains = [default_chain_for(lbl) for lbl in labels]
balance = compute_balance(stems)
gains = balance["gains_db"]

print("=" * 60)
print("R-036: Excerpt selection")
print("=" * 60)

excerpts = detect_sections(mix, SR, 4, 1.5)
print(f"Number of excerpts detected: {len(excerpts)}")
print(f"Excerpts: {excerpts}")

# Check different sections
section_count = len(excerpts)
print(f"Section count >= 3: {section_count >= 3}")

# Test edits persisted
el = ExcerptList(excerpts, 30.0)
el.remove(0)
el.add({"index": 99, "start_s": 1.0, "end_s": 2.5, "start_sample": int(1.0 * SR), "end_sample": int(2.5 * SR)})
path = out / "excerpts.json"
el.save(path)
el2 = ExcerptList.load(path)
edits_persisted = len(el2.excerpts) == len(el.excerpts) and el2.excerpts == el.excerpts
print(f"Edits persisted: {edits_persisted}")

print()
print("=" * 60)
print("R-037: Iterate on excerpts")
print("=" * 60)

el = ExcerptList(excerpts, 30.0)
t0 = time.perf_counter()
res = render_excerpts(stems, SR, chains, el, balance_gains_db=gains, master_gain_db=0.0)
excerpt_time = time.perf_counter() - t0

t0 = time.perf_counter()
full, _info = render_full(stems, SR, chains, balance_gains_db=gains, master_gain_db=0.0)
full_time = time.perf_counter() - t0

ratio = excerpt_time / max(full_time, 1e-9)
print(f"excerpt_time: {excerpt_time:.4f}s")
print(f"full_time: {full_time:.4f}s")
print(f"ratio: {ratio:.3f}")
print(f"ratio < 0.25: {ratio < 0.25}")

# Check for network imports
src = Path("mixer/excerpts.py").read_text()
has_network = any(bad in src for bad in ["socket", "urllib", "requests", "http.client"])
print(f"Has network imports: {has_network}")

print()
print("=" * 60)
print("R-038: Approve and apply to the whole song")
print("=" * 60)

full, info = approve_and_apply(stems, SR, chains, el, target_lufs=-14.0)
print(f"approve info: {info}")

lufs_target = -14.0
lufs_actual = info["lufs"]
lufs_diff = abs(lufs_actual - lufs_target)
print(f"LUFS target: {lufs_target}")
print(f"LUFS actual: {lufs_actual:.3f}")
print(f"LUFS diff: {lufs_diff:.3f}")
print(f"LUFS within 0.5 dB: {lufs_diff <= 0.5}")

true_peak_db = info["true_peak_db"]
print(f"True peak dBTP: {true_peak_db:.3f}")
print(f"True peak <= -1 dBTP: {true_peak_db <= -1.0}")

# Per-excerpt LUFS diff and spectral distance
res = render_excerpts(stems, SR, chains, el, balance_gains_db=info["balance_gains_db"],
                      master_gain_db=info["master_gain_db"], context_s=0.5)

def _lufs(mix, sr):
    d = reference_descriptors(StemData(audio=np.ascontiguousarray(mix, dtype=np.float64),
                                       sample_rate=sr, channels=mix.shape[1], source_path=""))
    return float(d["loudness_lufs"])

all_lufs_ok = True
all_spec_ok = True
for r in res:
    s, e = r["start_sample"], r["end_sample"]
    excerpt_mix = r["mix"]
    full_slice = full[s:e]
    lufs_ex = _lufs(excerpt_mix, SR)
    lufs_full = _lufs(full_slice, SR)
    sd = spectral_distance(excerpt_mix, full_slice, SR)
    lufs_diff_ex = abs(lufs_ex - lufs_full)
    print(f"  Excerpt {s//SR}-{e//SR}s: lufs_ex={lufs_ex:.3f} lufs_full={lufs_full:.3f} diff={lufs_diff_ex:.3f} spectral={sd:.4f}")
    if lufs_diff_ex > 0.5:
        all_lufs_ok = False
    if sd > 0.1:
        all_spec_ok = False

print(f"All per-excerpt LUFS diff <= 0.5: {all_lufs_ok}")
print(f"All per-excerpt spectral distance <= 0.1: {all_spec_ok}")

# Summary
print()
print("=" * 60)
print("SUMMARY")
print("=" * 60)
r36 = section_count >= 3 and edits_persisted
r37 = ratio < 0.25 and not has_network
r38 = lufs_diff <= 0.5 and true_peak_db <= -1.0 and all_lufs_ok and all_spec_ok
print(f"R-036 (detect_sections covers >=3 sections, edits persisted): {'VERIFIED' if r36 else 'FAILED'}")
print(f"R-037 (4x1.5s excerpt time < 25% of full render, no network): {'VERIFIED' if r37 else 'FAILED'}")
print(f"R-038 (LUFS within 0.5, true_peak <= -1, per-excerpt diff <=0.5, spectral <=0.1): {'VERIFIED' if r38 else 'FAILED'}")

# Save results
results = {
    "R-036": {
        "status": "VERIFIED" if r36 else "FAILED",
        "section_count": section_count,
        "edits_persisted": edits_persisted,
        "excerpts": excerpts
    },
    "R-037": {
        "status": "VERIFIED" if r37 else "FAILED",
        "excerpt_time": excerpt_time,
        "full_time": full_time,
        "ratio": ratio,
        "has_network_imports": has_network
    },
    "R-038": {
        "status": "VERIFIED" if r38 else "FAILED",
        "lufs_target": lufs_target,
        "lufs_actual": lufs_actual,
        "lufs_diff": lufs_diff,
        "true_peak_db": true_peak_db,
        "all_lufs_ok": all_lufs_ok,
        "all_spec_ok": all_spec_ok
    }
}

with open(out / "verify_results.json", "w") as f:
    json.dump(results, f, indent=2)
print(f"\nResults saved to {out}/verify_results.json")
