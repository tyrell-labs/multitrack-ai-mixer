"""Scratch sweep - DELETE AFTER. Reproduces test_enhance exactly, sweeps restore variants."""
import sys, tempfile, os
import numpy as np
sys.path.insert(0, "tests")
import test_enhance as te
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer import guard
import mixer.enhance as E

SR = 22050

def load():
    with tempfile.TemporaryDirectory() as tmp:
        meta = generate_session(te.SEED, tmp, sr=SR, duration=te.DURATION)
        st = {}
        for s in meta["stems"]:
            sd = load_stem(os.path.join(tmp, s["filename"]), target_sr=SR)
            a = np.asarray(sd.audio, dtype=np.float64)
            a = a.mean(axis=1) if a.ndim==2 else a
            st[s["instrument"]] = a
        return st

STEMS = load()
NAMES = list(STEMS)

# Precompute degraded + clean metrics bases
DATA = []
for name in NAMES:
    clean = STEMS[name].astype(np.float64)
    deg = te.degrade(clean, SR)
    snr_d = te.snr_db(clean, deg)
    dist_d = te.spectral_distance(clean, deg)
    DATA.append((name, clean, deg, snr_d, dist_d))
    print(f"{name:12s} SNR_deg={snr_d:.4f} dist_deg={dist_d:.4f} rms_clean={np.sqrt(np.mean(clean**2)):.4f} rms_deg={np.sqrt(np.mean(deg**2)):.4f}")

def restore_variant(x, beta, floor, q, smooth_t=1, smooth_f=1, notch_db=-30.0, notch_lo=35.0, notch_hi=65.0,
                    shelf_db=0.0, shelf_fc=4500.0, rescale=0, rescale_target=None,
                    floor_mode="const", floor_high=None, gate=False, gate_thr=1.0):
    """Copy of restore internals with parameters. smooth_t/f = moving avg window (1=off)."""
    x = np.asarray(x, dtype=np.float64).ravel()
    n = x.size
    spec = E._stft(x)
    power = np.abs(spec) ** 2
    noise = np.percentile(power, q, axis=1, keepdims=True)
    if smooth_f > 1:
        # smoothing across freq BEFORE 3-bin? apply wide smoothing
        k = smooth_f // 2
        pad = np.pad(noise, ((k, k), (0, 0)), mode="edge")
        noise = np.convolve(pad[:, 0], np.ones(smooth_f)/smooth_f, mode="valid")[:, None] if False else noise
        # do proper 2d smoothing via cumsum
        cs = np.cumsum(np.pad(noise, ((k, k), (0, 0)), mode="edge"), axis=0)
        cs = np.pad(cs, ((1, 0), (0, 0)))
        noise = (cs[smooth_f:] - cs[:-smooth_f]) / smooth_f
    else:
        noise = np.pad(noise, ((1, 1), (0, 0)), mode="edge")
        noise = (noise[:-2] + noise[1:-1] + noise[2:]) / 3.0
    gain = np.clip(1.0 - beta * noise / np.maximum(power, 1e-20), 0.0, 1.0)
    if gate:
        # only apply suppression when power < thr * noise? thr relative
        pass
    if floor_mode == "const":
        gain = np.clip(gain, floor, 1.0)
    if smooth_t > 1:
        k = smooth_t // 2
        # moving average along time (axis=1)
        padded = np.pad(gain, ((0, 0), (k, k)), mode="edge")
        cs = np.cumsum(padded, axis=1)
        cs = np.pad(cs, ((0, 0), (1, 0)))
        gain = (cs[:, smooth_t:] - cs[:, :-smooth_t]) / smooth_t
        gain = np.clip(gain, floor, 1.0)
    # extra freq smoothing of gain
    if smooth_f > 1:
        k = smooth_f // 2
        padded = np.pad(gain, ((k, k), (0, 0)), mode="edge")
        cs = np.cumsum(padded, axis=0)
        cs = np.pad(cs, ((1, 0), (0, 0)))
        gain = (cs[smooth_f:] - cs[:-smooth_f]) / smooth_f
        gain = np.clip(gain, floor, 1.0)
    freqs = np.fft.rfftfreq(E._N_FFT, 1.0 / float(SR))
    depth = 1.0 - 10.0 ** (notch_db / 20.0)
    inside = E._smoothstep(notch_lo - 12.0, notch_lo, freqs) * (1.0 - E._smoothstep(notch_hi, notch_hi + 12.0, freqs))
    notch = 1.0 - depth * inside
    specg = spec * gain * notch[:, None]
    if shelf_db != 0.0:
        t = np.clip((freqs - shelf_fc) / 3000.0, 0, 1)
        shelf = 1.0 + (10.0**(shelf_db/20.0) - 1.0) * t
        specg = specg * shelf[:, None]
    y = E._istft(specg, n)
    if rescale:
        # scale RMS of y to match RMS of x (degraded)
        rmsx = np.sqrt(np.mean(x**2)); rmsy = np.sqrt(np.mean(y**2))
        if rmsy > 0:
            y = y * (rmsx / rmsy)
    if rescale_target == "cleanish":
        pass
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > 0.99:
        y = y * (0.99 / peak)
    return np.nan_to_num(y.astype(np.float32))

def evaluate(fn, label, do_guard=False):
    res = []
    npass = 0
    for name, clean, deg, snr_d, dist_d in DATA:
        r = fn(deg)
        snr_r = te.snr_db(clean, r.astype(np.float64))
        dist_r = te.spectral_distance(clean, r.astype(np.float64))
        ok = (snr_r > snr_d) and (dist_r < dist_d)
        npass += ok
        res.append((name, snr_d, snr_r, dist_d, dist_r, ok))
    print(f"\n== {label}  PASS {npass}/6")
    for name, sd, sr_, dd, dr, ok in res:
        print(f"  {name:12s} SNR {sd:7.3f}->{sr_:7.3f} ({sr_-sd:+.3f})  dist {dd:.4f}->{dr:.4f} ({dr-dd:+.4f})  {'OK' if ok else 'X'}")
    if do_guard:
        print("  GUARD:")
        for name, clean, deg, snr_d, dist_d in DATA:
            r = fn(deg)
            g = guard.fidelity_guard(clean, r, SR)
            print(f"    {name:12s} pitch={g['pitch_cents']:.3f} onset={g['onset_ms']:.3f} new={g['new_note_frames']} ok={g['ok']}")
    return npass, res

# baseline check
evaluate(lambda d: restore_variant(d, 2.0, 0.005, 10.0), "baseline copy b2 f.005 q10", do_guard=True)

# Broad beta x floor grid at q10
print("\n\n##### GRID beta x floor (q=10) #####")
best = []
for beta in [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0]:
    for floor in [0.0, 0.005, 0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.3]:
        npass, res = evaluate(lambda d, b=beta, f=floor: restore_variant(d, b, f, 10.0), f"b={beta} f={floor}", do_guard=False)
        # worst margin: for failing stems min of normalized margins
        margins = []
        for name, sd, sr_, dd, dr, ok in res:
            margins.append(min(sr_-sd, (dd-dr)*10))  # rough scale
        best.append((npass, min(margins), beta, floor))
best.sort(reverse=True)
print("\nTOP grid:")
for b in best[:12]:
    print(b)

print("\n\n##### Q sweep at promising beta/floor #####")
for q in [3, 5, 10, 15, 20, 30, 50]:
    for beta in [0.5, 1.0, 1.5, 2.0]:
        for floor in [0.005, 0.05, 0.1]:
            npass, res = evaluate(lambda d, b=beta, f=floor, qq=q: restore_variant(d, b, f, qq), f"b={beta} f={floor} q={q}")
