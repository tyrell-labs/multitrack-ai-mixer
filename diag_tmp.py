"""Scratch diagnostic for R-032 tuning (deleted before finish)."""
import os, sys, tempfile, math
import numpy as np
from mixer.synth import generate_session
from mixer.loader import load_stem
from tests.test_enhance import degrade, snr_db, spectral_distance

SR=22050

def load_stems():
    with tempfile.TemporaryDirectory() as tmp:
        meta = generate_session(42, tmp, sr=SR, duration=5.0)
        out={}
        for s in meta["stems"]:
            stem=load_stem(os.path.join(tmp,s["filename"]), target_sr=SR)
            a=np.asarray(stem.audio,dtype=np.float64)
            out[s["instrument"]]=a.mean(axis=1) if a.ndim==2 else a
        return out

def report(restorer, stems, label=""):
    print(f"--- {label} ---")
    print(f"{'stem':12s} {'SNR_deg':>8s} {'SNR_rest':>8s} {'dSNR':>7s} {'dist_deg':>9s} {'dist_rest':>9s} {'dDist':>7s} both  optGain_dB")
    both=0
    for name, clean in stems.items():
        deg=degrade(clean,SR)
        res=np.asarray(restorer(deg.copy(),SR),dtype=np.float64)
        sd, sr_ = snr_db(clean,deg), snr_db(clean,res)
        dd, dr = spectral_distance(clean,deg), spectral_distance(clean,res)
        g=float(np.dot(clean,res)/max(np.dot(res,res),1e-20))
        og = 20*math.log10(g) if g>0 else float('nan')
        ok = (sr_>sd) and (dr<dd); both+=ok
        print(f"{name:12s} {sd:8.2f} {sr_:8.2f} {sr_-sd:+7.2f} {dd:9.4f} {dr:9.4f} {dr-dd:+7.4f} {ok}  {og:+.2f}")
    print(f"both: {both}/{len(stems)}")
    return both

if __name__=="__main__":
    from mixer.enhance import restore_track
    stems=load_stems()
    report(restore_track, stems, "current restore_track")
