
import sys, tempfile, os
import numpy as np
sys.path.insert(0, "tests")
import test_enhance as te
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer import guard
import mixer.enhance as E
SR=22050
def load():
    stems={}
    with tempfile.TemporaryDirectory() as tmp:
        meta=generate_session(te.SEED, tmp, sr=SR, duration=te.DURATION)
        for s in meta["stems"]:
            sd=load_stem(os.path.join(tmp, s["filename"]), target_sr=SR)
            a=np.asarray(sd.audio, dtype=np.float64)
            a=a.mean(axis=1) if a.ndim==2 else a
            stems[s["name"]]=a.copy()
    return stems
STEMS=load(); DEG={k:te.degrade(v,SR) for k,v in STEMS.items()}
DEF=dict(beta=E._BETA, floor=E._FLOOR, q=10, smooth_t=0, smooth_f=0, hf_shelf=False, rescale=False)
def restore_var(x, sr, beta, floor, q, smooth_t=0, smooth_f=0, hf_shelf=False, rescale=False):
    x=np.asarray(x, dtype=np.float64); x=x-x.mean(); n=len(x)
    X=E._stft(x, E._NFFT, E._HOP); mag=np.abs(X)
    noise=np.maximum(np.percentile(mag, q, axis=1, keepdims=True), 1e-12)
    G=np.maximum(1.0-(noise**beta)/np.maximum(mag**beta,1e-12),0.0)
    G=np.maximum(G, floor); G[:,0:4]=np.minimum(G[:,0:4],0.05)
    if smooth_t>0:
        kk=2*smooth_t+1; ker=np.ones(kk)/kk
        G=np.apply_along_axis(lambda r: np.convolve(np.pad(r,(smooth_t,smooth_t),mode="edge"),ker,mode="valid"),0,G)
    if smooth_f>0:
        kk=2*smooth_f+1; ker=np.ones(kk)/kk
        G=np.apply_along_axis(lambda r: np.convolve(np.pad(r,(smooth_f,smooth_f),mode="edge"),ker,mode="valid"),1,G)
    if hf_shelf:
        freqs=np.fft.rfftfreq(E._NFFT,1.0/float(sr))
        G[:,freqs>4500]=np.maximum(G[:,freqs>4500],0.3)
    Xr=X*G; y=E._istft(Xr, E._NFFT, E._HOP, n)
    if rescale:
        yy=y.copy(); yy=yy-yy.mean()
        if np.std(yy)>1e-12: y=x*(float(np.std(yy))/float(np.std(y)))
    peak=float(np.max(np.abs(y)))+1e-12
    if peak>0.99: y*=0.99/peak
    return np.asarray(y, dtype=np.float32)
def ev(fn, label, do_guard=False):
    print(f"== {label}")
    d={}
    for name,clean in STEMS.items():
        deg=DEG[name]; rest=fn(deg,SR)
        m=dict(snr_deg=te.snr_db(clean,deg), snr_rest=te.snr_db(clean,np.asarray(rest,dtype=np.float64)), dist_deg=te.spectral_distance(clean,deg), dist_rest=te.spectral_distance(clean,np.asarray(rest,dtype=np.float64)))
        ds=m["snr_rest"]-m["snr_deg"]; dd=m["dist_rest"]-m["dist_deg"]; ok=(ds>0 and dd<0)
        d[name]=dict(**m, dsnr=ds, ddist=dd, ok=ok)
        print(f"  {name:12s} SNR {m['snr_deg']:7.3f}->{m['snr_rest']:7.3f} ({ds:+.3f}) dist {m['dist_deg']:.4f}->{m['dist_rest']:.4f} ({dd:+.4f}) {'OK' if ok else 'X'}")
    c=sum(v["ok"] for v in d.values()); print(f"  PASS {c}/6")
    if do_guard:
        print("  GUARD:")
        for name,clean in STEMS.items():
            g=guard.fidelity_guard(clean, fn(DEG[name],SR), SR)
            print(f"    {name:12s} pitch={g['pitch_cents']:.3f} onset={g['onset_ms']:.3f} new={g['new_note_frames']} ok={g['ok']}")
    return d
if __name__=="__main__":
    for beta in (0.6,0.7,0.75,0.8,0.9,1.0,1.1,1.25,1.5):
        ev(lambda x,s,b=beta: restore_var(x,s,b,0.005,10), f"b={beta} f=0.005 q=10")
    for (st,sf) in ((1,0),(2,0),(3,0),(0,1),(0,2),(0,3),(1,1),(2,2),(1,2),(2,1)):
        ev(lambda x,s,st=st,sf=sf: restore_var(x,s,2.0,0.005,10,st,sf), f"baseline smooth t={st} f={sf}")
    ev(lambda x,s: restore_var(x,s,2.0,0.005,10,0,0,True,False), "baseline hf_shelf")
    ev(lambda x,s: restore_var(x,s,2.0,0.005,10,0,0,False,True), "baseline rescale")
    ev(lambda x,s: restore_var(x,s,2.0,0.005,10,2,0,True,False), "baseline t2+hf")
    ev(lambda x,s: restore_var(x,s,0.9,0.005,10,1,1,False,False), "b0.9 t1f1")
