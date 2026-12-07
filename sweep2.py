from exp import score
base=dict(q=30,beta=1.2,floor=0.04,exp=1.0,shelf_db=6.0,shelf_gate_k=1.0,pres='mean',notch_db=-30.0,notch_lo=35.0,notch_hi=65.0,fsmooth=True)
# shelf variants
for sd in (0,2,4,6,8):
    for k in (1,2,4):
        c=dict(base,shelf_db=sd,shelf_gate_k=k); b,r=score(c)
        print(f"shelf{sd}k{k}: both={b}/6 dSNR={[r_[3] for r_ in r]} dDist={[r_[6] for r_ in r]}")
