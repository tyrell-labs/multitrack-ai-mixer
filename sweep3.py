from exp import score, _stems, restore
from tests.test_enhance import degrade, snr_db, spectral_distance
import numpy as np
# Inspect pad: what does rest do vs clean? band energies
SR=22050
for name in ('pad','drums'):
    clean=_stems[name]; deg=degrade(clean,SR)
    print(name, 'clean RMS', round(float(np.sqrt((clean**2).mean())),4), 'peak', round(float(np.abs(clean).max()),3))
    print('  low-SNR only? err RMS', round(float(np.sqrt(((deg-clean)**2).mean())),4))
# try gate variants
base=dict(q=30,beta=1.2,floor=0.04,exp=1.0,shelf_db=4.0,shelf_gate_k=1.0,pres='mean',notch_db=-30.0,notch_lo=35.0,notch_hi=65.0,fsmooth=True)
for expn in (0.5,1.0,1.5,2.0):
    for fl in (0.02,0.04,0.1):
        c=dict(base,exp=expn,floor=fl); b,r=score(c)
        print(f"exp{expn} fl{fl}: both={b}/6 dSNR={[r_[3] for r_ in r]} dDist={[r_[6] for r_ in r]}")
