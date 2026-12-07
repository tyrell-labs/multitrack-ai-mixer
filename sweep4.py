from exp import score, _stems
from mixer.separate import stft, istft
from tests.test_enhance import degrade, snr_db, spectral_distance
import numpy as np
SR=22050; N=2048; HOP=512
# identity with proper normalisation: 1/hop*? measured gain ~1.979 -> normalise output by the WOLA sum
# implement own stft/istft: stft same but istft divides by window-sum envelope
freqs=np.fft.rfftfreq(N,1/SR)
def stft2(x):
    return stft(x,N,HOP)
def istft2(S,n):
    win=0.5-0.5*np.cos(2*np.pi*np.arange(N)/N)
    frames=np.fft.irfft(S.T,n=N,axis=1)
    nf=S.shape[1]
    out=np.zeros((nf-1)*HOP+N); wss=np.zeros_like(out)
    for i in range(nf):
        out[i*HOP:i*HOP+N]+=frames[i]*win; wss[i*HOP:i*HOP+N]+=win**2
    out=out[HOP:HOP+n]; w= wss[HOP:HOP+n]
    return out/np.maximum(w,1e-8)

def restore2(x, cfg):
    x=np.asarray(x,dtype=np.float64).ravel(); n=len(x)
    spec=stft2(x); mag=np.abs(spec); P=mag**2
    q=cfg.get('q',10); beta=cfg.get('beta',1.0); floor=cfg.get('floor',0.04)
    noise=np.percentile(P,q,axis=1,keepdims=True)
    if cfg.get('fsmooth'):
        noise=np.pad(noise,((1,1),(0,0)),mode='edge'); noise=(noise[:-2]+noise[1:-1]+noise[2:])/3
    g=np.clip(1.0-beta*noise/np.maximum(P,1e-20),0,1)
    g=np.clip(g,floor,1.0)
    sh_db=cfg.get('shelf_db',6.0); shelf=10**(sh_db/20)
    hf=1/(1+np.exp(-(freqs-7000.0)/1500.0)); base_eq=1+(shelf-1)*hf
    k=cfg.get('shelf_gate_k',1.0)
    pres=np.mean(g,axis=1)
    eq=1+(base_eq-1)*(pres**k)
    lo,hi=cfg.get('notch_lo',35.0),cfg.get('notch_hi',65.0)
    depth=1-10**(cfg.get('notch_db',-30.0)/20); ramp=12.0
    def ss(a,b,f):
        t=np.clip((f-a)/(b-a),0,1); return t*t*(3-2*t)
    inside=ss(lo-ramp,lo,freqs)*(1-ss(hi,hi+ramp,freqs))
    eq=eq*(1-depth*inside); eq[0]=1.0
    y=istft2(spec*g*eq[:,None],n)
    peak=float(np.max(np.abs(y))) if len(y) else 0
    if peak>0.99: y*=0.99/peak
    return np.nan_to_num(y.astype(np.float32))

def score2(cfg):
    both=0; rows=[]
    for name,clean in _stems.items():
        deg=degrade(clean,SR); res=restore2(deg.copy(),cfg)
        d0,d1=snr_db(clean,deg),snr_db(clean,res); s0,s1=spectral_distance(clean,deg),spectral_distance(clean,res)
        ok=(d1>d0) and (s1<s0); both+=ok
        rows.append((name,round(d0,2),round(d1,2),round(d1-d0,2),round(s0,4),round(s1,4),round(s1-s0,4),ok))
    return both,rows

for q in (10,20,30):
    for beta in (0.8,1.0,1.2):
        for sd in (0.0,4.0,6.0):
            c=dict(q=q,beta=beta,shelf_db=sd,fsmooth=True); b,r=score2(c)
            print(f"q{q} b{beta} shelf{sd}: both={b}/6 dSNR={[r_[3] for r_ in r]} dDist={[r_[6] for r_ in r]}")
