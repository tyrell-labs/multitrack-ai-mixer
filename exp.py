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

from mixer.separate import stft as _stft, istft as _istft
SR=22050; N_FFT=2048; HOP=512
_stems={}
with tempfile.TemporaryDirectory() as _tmp:
    _meta=generate_session(42,_tmp,sr=SR,duration=5.0)
    for _s in _meta["stems"]:
        _stem=load_stem(os.path.join(_tmp,_s["filename"]),target_sr=SR)
        _a=np.asarray(_stem.audio,dtype=np.float64); _a=_a.mean(axis=1) if _a.ndim==2 else _a
        _stems[_s["instrument"]]=_a.astype(np.float64)

def restore(x,sr,cfg):
    x=np.asarray(x,dtype=np.float64).ravel(); n=len(x)
    spec=_stft(x,n_fft=N_FFT,hop=HOP); mag=np.abs(spec)
    freqs=np.fft.rfftfreq(N_FFT,1.0/float(sr)); P=mag**2
    q=cfg.get('q',10); beta=cfg.get('beta',1.0); floor=cfg.get('floor',0.05); expn=cfg.get('exp',1.0)
    noise=np.percentile(P,q,axis=1,keepdims=True)
    if cfg.get('fsmooth'):
        noise=np.pad(noise,((1,1),(0,0)),mode='edge'); noise=(noise[:-2]+noise[1:-1]+noise[2:])/3
    g=np.clip(1.0-beta*noise/np.maximum(P,1e-20),0,1)**expn
    g=np.clip(g,floor,1.0)
    sh_db=cfg.get('shelf_db',6.0); sh_fc=cfg.get('shelf_fc',7000.0); sh_bw=cfg.get('shelf_bw',1500.0)
    shelf=10**(sh_db/20); hf=1/(1+np.exp(-(freqs-sh_fc)/sh_bw)); base_eq=1+(shelf-1)*hf
    k=cfg.get('shelf_gate_k',1.0)
    pres=np.mean(g,axis=1) if cfg.get('pres')=='mean' else np.median(g,axis=1)
    eq=1+(base_eq-1)*(pres**k)
    lo,hi=cfg.get('notch_lo',35.0),cfg.get('notch_hi',65.0)
    depth=1-10**(cfg.get('notch_db',-30.0)/20); ramp=cfg.get('notch_ramp',12.0)
    def ss(a,b,f):
        t=np.clip((f-a)/(b-a),0,1); return t*t*(3-2*t)
    inside=ss(lo-ramp,lo,freqs)*(1-ss(hi,hi+ramp,freqs))
    eq=eq*(1-depth*inside); eq[0]=1.0
    y=_istft(spec*g*eq[:,None],n_fft=N_FFT,hop=HOP,length=n)
    peak=float(np.max(np.abs(y))) if len(y) else 0
    if peak>0.99: y*=0.99/peak
    return np.nan_to_num(y.astype(np.float32))

def score(cfg, verbose=False):
    rows=[]; both=0
    for name,clean in _stems.items():
        deg=degrade(clean,SR); res=restore(deg.copy(),SR,cfg)
        d0,d1=snr_db(clean,deg),snr_db(clean,res)
        s0,s1=spectral_distance(clean,deg),spectral_distance(clean,res)
        ok=(d1>d0) and (s1<s0); both+=ok
        rows.append((name,round(d0,2),round(d1,2),round(d1-d0,2),round(s0,4),round(s1,4),round(s1-s0,4),ok))
    if verbose:
        for r in rows: print(r)
    return both, rows

if __name__=='__main__':
    base=dict(q=10,beta=1.0,floor=0.04,exp=1.0,shelf_db=6.0,shelf_gate_k=1.0,pres='mean',notch_db=-30.0,notch_lo=35.0,notch_hi=65.0,fsmooth=True)
    for q in (5,10,15,20,30):
        for beta in (0.8,1.0,1.2):
            c=dict(base,q=q,beta=beta); b,r=score(c)
            print(f"q{q} b{beta}: both={b}/6 dSNR={[r_[3] for r_ in r]} dDist={[r_[6] for r_ in r]}")
