import os, sys, tempfile, numpy as np
sys.path.insert(0, "tests")
import test_enhance as te
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer import guard
from mixer.enhance import restore_track

SR = 22050
with tempfile.TemporaryDirectory() as tmp:
    meta = generate_session(te.SEED, tmp, sr=SR, duration=te.DURATION)
    st = {}
    for s in meta["stems"]:
        stem = load_stem(os.path.join(tmp, s["filename"]), target_sr=SR)
        a = np.asarray(stem.audio, dtype=np.float64)
        st[s["instrument"]] = a.mean(axis=1) if a.ndim == 2 else a

clean = st["pad"]
deg = te.degrade(clean, SR)
rest = restore_track(deg, SR).astype(np.float64)

hop = max(1, int(round(0.01*SR)))
n = int(min(len(clean), len(rest)))
m = (n - hop)//hop
ec = np.array([float(np.sqrt(np.mean(clean[i*hop:(i+1)*hop]**2))) for i in range(m)])
er = np.array([float(np.sqrt(np.mean(rest[i*hop:(i+1)*hop]**2))) for i in range(m)])
ed = np.array([float(np.sqrt(np.mean(deg[i*hop:(i+1)*hop]**2))) for i in range(m)])
quiet = ec < 0.02
newly = er > 0.05
idx = np.where(quiet & newly)[0]
print("new-noted frames:", idx.tolist())
for i in idx:
    t = i*hop/SR
    print(f"frame {i} t={t:.2f}s clean_rms={ec[i]:.4f} deg_rms={ed[i]:.4f} rest_rms={er[i]:.4f}")
    print("clean ctx RMS:", [f"{ec[j]:.3f}" for j in range(max(0,i-3), min(m,i+4))])
    print("rest  ctx RMS:", [f"{er[j]:.3f}" for j in range(max(0,i-3), min(m,i+4))])
print("pad clean rms overall", float(np.sqrt(np.mean(clean**2))))
print("SNR deg", te.snr_db(clean,deg), "SNR rest", te.snr_db(clean,rest))
print("dist deg", te.spectral_distance(clean,deg), "dist rest", te.spectral_distance(clean,rest))
