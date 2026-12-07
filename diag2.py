import numpy as np
from mixer.separate import stft, istft
from exp import _stems
from tests.test_enhance import degrade, snr_db
SR=22050; N=2048; HOP=512
freqs=np.fft.rfftfreq(N,1/SR)
for name in ('pad','drums','bass'):
    clean=_stems[name]; deg=degrade(clean,SR)
    S=stft(clean,N,HOP); D=stft(deg,N,HOP)
    e=np.abs(D-S); sig=np.abs(S)
    # bins where sig is strong, does |D| exceed sig?
    strong=sig>np.percentile(sig,90)
    print(name, "median |D|/|S| strong bins:", round(float(np.median((np.abs(D)[strong])/(sig[strong]+1e-12))),3))
    # per-band error energy
    for lo,hi in [(0,100),(100,1000),(1000,4500),(4500,11025)]:
        m=(freqs>=lo)&(freqs<hi)
        eE=float(np.mean(np.abs(D-S)[m]**2)); sE=float(np.mean(sig[m]**2))
        print(f"   {lo}-{hi}Hz err/sig = {eE/(sE+1e-30):.4f}")
    # identity check: reconstruct clean via stft/istft
    rec=istft(S,N,HOP,length=len(clean))
    print("   identity SNR:", round(snr_db(clean, rec),1))
    # identity with deg
    recd=istft(D,N,HOP,length=len(deg))
    print("   identity-on-degraded SNR:", round(snr_db(clean, recd),2), "vs degraded:", round(snr_db(clean,deg),2))

# check with hop=256
print("=== hop 256 ===")
for name in ('pad','bass'):
    clean=_stems[name]; deg=degrade(clean,SR)
    S=stft(clean,N,256); D=stft(deg,N,256)
    rec=istft(S,N,256,length=len(clean))
    print(name,'identity SNR hop256:', round(snr_db(clean,rec),1))
    recd=istft(D,N,256,length=len(deg))
    print(name,'identity-on-deg hop256:', round(snr_db(clean,recd),2))
