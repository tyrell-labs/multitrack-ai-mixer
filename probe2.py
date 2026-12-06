import tempfile, os
import numpy as np
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer.detect import _features

def stereo_feats(stem):
    a=np.asarray(stem.audio,dtype=np.float64)
    if a.shape[1]<2: return dict(ch=1, corr=None, mono_ratio=None)
    l,r=a[:,0],a[:,1]
    corr=np.corrcoef(l,r)[0,1]
    rmsl=np.sqrt(np.mean(l**2)); rmsr=np.sqrt(np.mean(r**2))
    mono=np.sqrt(np.mean(((l+r)/2)**2)); side=np.sqrt(np.mean(((l-r)/2)**2))
    return dict(ch=2, corr=float(corr), mono_ratio=float(mono/(side+1e-9)), rms_ratio=float(min(rmsl,rmsr)/max(rmsl,rmsr)))

for seed in [0,1]:
    d=tempfile.mkdtemp()
    generate_session(seed, os.path.join(d,'s'), sr=16000, duration=2.0)
    print(f'--- seed {seed} ---')
    for s in sorted(os.listdir(os.path.join(d,'s'))):
        if not s.endswith('.wav'): continue
        stem=load_stem(os.path.join(d,'s',s), target_sr=16000)
        f=_features(stem); sf=stereo_feats(stem)
        print(f"{s:18s} cent={f['centroid_hz']:7.0f} zcr={f['zcr']:.3f} onset={f['onset_density']:.1f} low={f['low']:.2f} lowmid={f['lowmid']:.2f} pres={f['presence']:.2f} high={f['high']:.2f} crest={f['crest_db']:.1f} stereo={sf}")
