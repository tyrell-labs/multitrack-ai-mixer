import numpy as np
from exp import _stems
from tests.test_enhance import degrade, snr_db
from mixer.separate import stft
SR=22050; N=2048; HOP=512
freqs=np.fft.rfftfreq(N,1/SR)
clean=_stems['pad']; deg=degrade(clean,SR)
D=stft(deg,N,HOP); S=stft(clean,N,HOP)
PD=np.abs(D)**2; PS=np.abs(S)**2
for q in (10,20,30,50):
    noise=np.percentile(PD,q,axis=1)
    # 'signal' power proxy: PS; noise-only if PS << noise
    ratio=noise/np.maximum(PS,1e-20)
    print(f"q{q}: median noise/PS over all bins {np.median(ratio):.3f}  bins above 4.5kHz {np.median(ratio[freqs>=4500]):.3f} below {np.median(ratio[freqs<1000]):.3f}")
# What does pad look like: RMS per 50ms
print('pad frame RMS:', [round(float(np.sqrt((b**2).mean())),3) for b in np.array_split(clean,20)])
print('pad spectrum peak freqs (clean):', freqs[np.argsort(np.mean(PS,axis=1))[::-1][:8]].round(0))
print('pad spectrum peak freqs (deg):', freqs[np.argsort(np.mean(PD,axis=1))[::-1][:8]].round(0))
# gate response where PS matters
noise=np.percentile(PD,20,axis=1)
g=np.clip(1-noise/np.maximum(PD,1e-20),0,1)
print('gate>0.5 fraction:', round(float((g>0.5).mean()),3), ' bins HF:', round(float((g[freqs>=4500]>0.5).mean()),3))
