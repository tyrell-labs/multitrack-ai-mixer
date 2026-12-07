import numpy as np, itertools
from mixer.separate import stft, istft
from diag_tmp import load_stems
from tests.test_enhance import degrade, snr_db, spectral_distance
SR=22050; N_FFT=2048; HOP=512
stems=load_stems()

def restore(x, sr, cfg):
    x=np.asarray(x,dtype=np.float64).ravel(); n=len(x)
    spec=stft(x,n_fft=N_FFT,hop=HOP); mag=np.abs(spec)
    freqs=np.fft.rfftfreq(N_FFT,1.0/float(sr))
    P=mag**2
    q=cfg.get('q',10); beta=cfg.get('beta',1.0); floor=cfg.get('floor',0.05)
    exp=cfg.get('exp',1.0)
    noise=np.percentile(P,q,axis=1,keepdims=True)
    # smooth over freq (3 bins) to stabilise
    if cfg.get('fsmooth'):
        noise=np.pad(noise,((1,1),(0,0)),mode='edge')
        noise=(noise[:-2]+noise[1:-1]+noise[2:])/3
    g=np.clip(1.0-beta*noise/np.maximum(P,1e-20),0,1)**exp
    g=np.clip(g,floor,1.0)
    # shelf with gate-scaling
    sh_db=cfg.get('shelf_db',6.0); sh_fc=cfg.get('shelf_fc',7000.0); sh_bw=cfg.get('shelf_bw',1500.0)
    shelf=10**(sh_db/20); hf=1/(1+np.exp(-(freqs-sh_fc)/sh_bw))
    base_eq=1+(shelf-1)*hf  # (F,)
    k=cfg.get('shelf_gate_k',1.0)
    # per-bin presence = mean gate over time (or median)
    pres=np.mean(g,axis=1) if cfg.get('pres')=='mean' else np.median(g,axis=1)
    eq=1+(base_eq-1)*(pres**k)   # (F,)
    # notch: flat wide with raised-cosine edges
    lo,hi=cfg.get('notch_lo',35.0),cfg.get('notch_hi',65.0)
    depth=1-10**(cfg.get('notch_db',-30.0)/20)
    nf=np.ones_like(freqs)
    ramp=cfg.get('notch_ramp',12.0)
    def smoothstep(a,b,f):
        t=np.clip((f-a)/(b-a),0,1); return t*t*(3-2*t)
    inside=smoothstep(lo-ramp,lo,freqs)*(1-smoothstep(hi,hi+ramp,freqs))
    nf=1-depth*inside
    eq=eq*nf; eq[0]=1.0
    y=istft(spec*g*eq[:,None],n_fft=N_FFT,hop=HOP,length=n)
    peak=float(np.max(np.abs(y))) if len(y) else 0
    if peak>0.99: y*=0.99/peak
    return np.nan_to_num(y.astype(np.float32))

def score(cfg):
    rows=[]; both=0
    for name,clean in stems.items():
        deg=degrade(clean,SR); res=restore(deg.copy(),SR,cfg)
        d0,d1=snr_db(clean,deg),snr_db(clean,res)
        s0,s1=spectral_distance(clean,deg),spectral_distance(clean,res)
        ok=(d1>d0) and (s1<s0); both+=ok
        rows.append((name,round(d0,2),round(d1,2),round(d1-d0,2),round(s0,4),round(s1,4),round(s1-s0,4),ok))
    return both,rows

base=dict(q=10,beta=1.0,floor=0.04,exp=1.0,shelf_db=6.0,shelf_gate_k=1.0,pres='mean',notch_db=-30.0,notch_lo=35.0,notch_hi=65.0,fsmooth=True)
for q in (5,10,15,20,30):
    for beta in (0.8,1.0,1.2):
        c=dict(base,q=q,beta=beta); b,r=score(c)
        print(f"q{q} b{beta}: both={b}/6  dSNR={[r_[3] for r_ in r]} dDist={[r_[6] for r_ in r]}")
