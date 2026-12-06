import numpy as np
import mixer.processed as pm, mixer.synth as synth, tempfile, os
from mixer.loader import load_stem
from diag_r040 import apply_eq, apply_reverb, apply_compression, SR, SEEDS, INSTRUMENTS
from diag_r040 import features2, spec_slope, band_ratios, envelope_q
print(f"{'inst':12s} {'cond':8s} {'peakraw':>7s} {'slope':>6s} {'band[' + ','.join(f'{x:+.2f}' for x in range(8)) + ']'} crest99 q92_p10 flat sil ac1 ac_med flux")

def print_row(inst, cond, a, seeds):
    vals=[]
    for a2 in a:
        f=features2(a2,SR)
        f.update(spec_slope(a2,SR)); f.update(band_ratios(a2,SR)); f.update(envelope_q(a2,SR))
        vals.append(f)
    m={k: float(np.mean([v[k] for v in vals])) for k in vals[0]}
    bands=[m[f'b{i}'] for i in range(8)]
    print(f"{inst:12s} {cond:8s} {m['peak_raw']:7.3f} {m['slope']:+6.2f} [{','.join(f'{x:+.2f}' for x in bands)}] {m['crest99']:6.2f} {m['q92_p10']:5.2f} {m['flatness']:.2f} {m['silence05']:.2f} {m['ac1']:+.2f} {m['ac_med']:+.2f} {m['flux95']:.3f}")

for inst in INSTRUMENTS:
    conds={'dry':[],'eq':[],'reverb':[],'comp':[]}
    for s in SEEDS:
        with tempfile.TemporaryDirectory() as tmp:
            sess=synth.generate_session(seed=s,out_dir=tmp,sr=SR,duration=5.0)
            stem=[st for st in sess['stems'] if st['instrument']==inst][0]
            a=load_stem(os.path.join(tmp,stem['filename']),target_sr=SR).audio
            conds['dry'].append(a); conds['eq'].append(apply_eq(a)); conds['reverb'].append(apply_reverb(a)); conds['comp'].append(apply_compression(a))
    for c in ['dry','eq','reverb','comp']: print_row(inst,c,conds[c],SEEDS)

# also print definitions for bands
print("BANDS Hz", pm._BAND_EDGES)
