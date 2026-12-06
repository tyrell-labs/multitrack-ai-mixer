import os, sys, tempfile
import numpy as np
sys.path.insert(0, "/work")
from mixer.synth import generate_session
from mixer.loader import load_stem
import mixer.processed as P

import importlib.util
spec = importlib.util.spec_from_file_location("tp", "/work/tests/test_processed.py")
tp = importlib.util.module_from_spec(spec); spec.loader.exec_module(tp)
SR = tp.SR

rows=[]
with tempfile.TemporaryDirectory() as tmp:
    for seed in tp.SEEDS:
        meta = generate_session(seed, tmp, sr=SR, duration=tp.DURATION)
        for stem in meta["stems"]:
            inst = stem.get("instrument", stem.get("name","?"))
            audio = load_stem(os.path.join(tmp, stem["filename"]), target_sr=SR).audio
            for kind, a in [("dry",audio),("eq",tp.apply_eq(audio)),("reverb",tp.apply_reverb(audio,seed=seed)),("comp",tp.apply_compression(audio))]:
                f = P._extract(a, SR)
                cls = P._guess_class(f) if f else "?"
                score = P.processed_score(a, SR)
                eq = P._eq_sub(f, cls) if f else 0
                rev = P._reverb_sub(f, cls) if f else 0
                comp = P._comp_sub(f, cls) if f else 0
                rows.append((inst,kind,cls,score,eq,rev,comp,f))

print("=== per (instrument,condition)")
for inst in sorted(set(r[0] for r in rows)):
    for kind in ["dry","eq","reverb","comp"]:
        rs=[r for r in rows if r[0]==inst and r[1]==kind]
        if not rs: continue
        m=lambda i: float(np.mean([r[i] for r in rs]))
        pk=float(np.mean([r[7]["peak"] for r in rs])); sil=float(np.mean([r[7]["silence05"] for r in rs]))
        ac=float(np.mean([r[7]["ac1"] for r in rs])); fl=float(np.mean([r[7]["flux95"] for r in rs]))
        cls_mode = max(set(r[2] for r in rs), key=lambda c: sum(1 for r in rs if r[2]==c))
        print(f"{inst:12s} {kind:6s} n={len(rs)} score={m(3):.3f} flag={np.mean([r[3]>P.THRESHOLD for r in rs]):.2f} eq={m(4):.2f} rev={m(5):.2f} comp={m(6):.2f} cls={cls_mode} peak={pk:.3f} sil={sil:.2f} ac1={ac:.2f} flux={fl:.2f}")

print("\n=== pooled")
for kind in ["dry","eq","reverb","comp"]:
    s=np.array([r[3] for r in rows if r[1]==kind])
    print(kind, "n",len(s), "p10/50/90", np.round(np.percentile(s,[10,50,90]),3), "flag", float(np.mean(s>P.THRESHOLD)))
    for name,i in [("eq",4),("rev",5),("comp",6)]:
        v=np.array([r[i] for r in rows if r[1]==kind]); print("  ",name, np.round(np.percentile(v,[10,50,90]),3))

print("\n=== dry features per instrument")
for inst in sorted(set(r[0] for r in rows)):
    rs=[r for r in rows if r[0]==inst and r[1]=="dry"]
    for k in ["hi_sub","mid_sub","hi_mid","slope","frac_sub","frac_mid","frac_high","flatness","flat_dev","q99_p50"]:
        vals=[r[7][k] for r in rs]
        print(f"{inst:12s} {k:10s} {np.mean(vals):+.3f} +- {np.std(vals):.3f} range {np.min(vals):+.2f}..{np.max(vals):+.2f}")
print("\n=== EQ shifts eq-dry and eq_abs")
for inst in sorted(set(r[0] for r in rows)):
    d=[r[7] for r in rows if r[0]==inst and r[1]=="dry"]; e=[r[7] for r in rows if r[0]==inst and r[1]=="eq"]
    print(inst, {k: round(float(np.mean([x[k] for x in e])-np.mean([x[k] for x in d])),3) for k in ["hi_sub","mid_sub","hi_mid","slope"]}, "eq_abs", {k: round(float(np.mean([x[k] for x in e])),3) for k in ["hi_sub","mid_sub","hi_mid","slope"]})
print("\n=== reverb shifts")
for inst in sorted(set(r[0] for r in rows)):
    d=[r[7] for r in rows if r[0]==inst and r[1]=="dry"]; e=[r[7] for r in rows if r[0]==inst and r[1]=="reverb"]
    print(inst, {k: round(float(np.mean([x[k] for x in e])-np.mean([x[k] for x in d])),3) for k in ["silence05","ac1","flux95"]})
print("\n=== comp peak+q99")
for inst in sorted(set(r[0] for r in rows)):
    d=[r[7] for r in rows if r[0]==inst and r[1]=="dry"]; e=[r[7] for r in rows if r[0]==inst and r[1]=="comp"]
    print(inst, "peak", round(float(np.mean([x['peak'] for x in d])),3), round(float(np.mean([x['peak'] for x in e])),3), "q99", round(float(np.mean([x['q99_p50'] for x in d])),2), round(float(np.mean([x['q99_p50'] for x in e])),2))
