"""CLI: python -m mixer synth|info|detect|run|set|cloud-preview|report|serve. Spec: contract §7, §8, phase2 §6-7, phase4 §R-035. cloud-preview is opt-in, offline estimate-only by default (estimate-only never sends).
Plan helpers: validate_mix_plan (tiny stdlib schema check), render_plan_markdown.
"""
from __future__ import annotations
import argparse, hashlib, json, math, sys
from pathlib import Path
import numpy as np
from .loader import LoaderError, load_stem
from .synth import generate_session
from .detect import detect_instrument
from .descriptors import reference_descriptors
from .engine import MixerError, apply_chain, compute_balance, default_chain_for, master_mix, validate_chain, write_wav, CHAIN_RANGES

def _schema_path():
    return Path(__file__).resolve().parent / "schemas" / "mix-plan.schema.json"
def _load_schema():
    return json.loads(_schema_path().read_text())
def validate_mix_plan(plan, schema=None):
    if schema is None: schema=_load_schema()
    errs=[]
    def is_num(x): return isinstance(x,(int,float)) and not isinstance(x,bool)
    def req(obj,keys,path):
        if not isinstance(obj,dict): errs.append(f"{path}: expected object"); return False
        for k in keys:
            if k not in obj: errs.append(f"{path}.{k}: missing required")
        return True
    def chk(obj,prop,types,path,minv=None,maxv=None,minlen=None):
        if prop not in obj: return
        v=obj[prop]
        if types=="number":
            if not is_num(v): errs.append(f"{path}.{prop}: expected number"); return
            if minv is not None and v<minv: errs.append(f"{path}.{prop}: < {minv}")
            if maxv is not None and v>maxv: errs.append(f"{path}.{prop}: > {maxv}")
        elif types=="integer":
            if not isinstance(v,int) or isinstance(v,bool): errs.append(f"{path}.{prop}: expected integer"); return
            if minv is not None and v<minv: errs.append(f"{path}.{prop}: < {minv}")
        elif types=="string":
            if not isinstance(v,str): errs.append(f"{path}.{prop}: expected string"); return
            if minlen is not None and len(v)<minlen: errs.append(f"{path}.{prop}: too short")
        elif types=="array":
            if not isinstance(v,list): errs.append(f"{path}.{prop}: expected array"); return
            if minlen is not None and len(v)<minlen: errs.append(f"{path}.{prop}: too short")
    if req(plan, schema.get("required",[]), "$"):
        chk(plan,"version","string","$",minlen=1)
        chk(plan,"sample_rate","integer","$",minv=1)
        chk(plan,"tracks","array","$",minlen=1)
        if isinstance(plan.get("tracks"),list):
            for i,t in enumerate(plan["tracks"]):
                tp=f"$.tracks[{i}]"
                if req(t,["name","source","chain","gain_db"],tp):
                    chk(t,"name","string",tp,minlen=1); chk(t,"source","string",tp,minlen=1); chk(t,"gain_db","number",tp,minv=-24,maxv=12)
                    if "detected_label" in t: chk(t,"detected_label","string",tp)
                    req(t["chain"],["hpf_freq_hz","low_shelf_freq_hz","low_shelf_gain_db","peak_freq_hz","peak_gain_db","peak_q","high_shelf_freq_hz","high_shelf_gain_db","comp_threshold_db","comp_ratio","comp_attack_ms","comp_release_ms","gain_db"],tp+".chain")
                    for k,(lo,hi) in CHAIN_RANGES.items():
                        if k in t["chain"]: chk(t["chain"],k,"number",tp+".chain",minv=lo,maxv=hi)
        req(plan.get("balance",{}),["gains_db"],"$.balance")
        if isinstance(plan.get("balance"),dict) and "gains_db" in plan["balance"]:
            if not isinstance(plan["balance"]["gains_db"],list): errs.append("$.balance.gains_db: expected array")
        req(plan.get("master",{}),["target_lufs","max_true_peak_db"],"$.master")
        if isinstance(plan.get("master"),dict):
            chk(plan["master"],"target_lufs","number","$.master",minv=-40,maxv=0)
            chk(plan["master"],"max_true_peak_db","number","$.master",minv=-6,maxv=0)
    if errs: raise MixerError("invalid mix-plan: "+"; ".join(errs))
    return plan
def render_plan_markdown(plan):
    L=["# Mix plan","",f"Version: {plan['version']}  Sr: {plan['sample_rate']} Hz",f"Master target: {plan['master']['target_lufs']} LUFS (ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)), max true peak {plan['master']['max_true_peak_db']} dBTP","",f"Balance gains_db: {plan['balance'].get('gains_db')}",""]
    for t in plan["tracks"]:
        c=t["chain"]
        L+=[f"## {t['name']} ({t.get('detected_label','?')}) — {t['source']}","",
            f"1. **Sample Alchemy / Channel EQ high-pass**: {c['hpf_freq_hz']:.1f} Hz",
            f"2. **Channel EQ low-shelf**: {c['low_shelf_freq_hz']:.1f} Hz, {c['low_shelf_gain_db']:+.2f} dB",
            f"3. **Channel EQ peak**: {c['peak_freq_hz']:.1f} Hz, {c['peak_gain_db']:+.2f} dB, Q {c['peak_q']:.2f}",
            f"4. **Channel EQ high-shelf**: {c['high_shelf_freq_hz']:.1f} Hz, {c['high_shelf_gain_db']:+.2f} dB",
            f"5. **Compressor**: threshold {c['comp_threshold_db']:.1f} dB, ratio {c['comp_ratio']:.1f}:1, attack {c['comp_attack_ms']:.1f} ms, release {c['comp_release_ms']:.1f} ms",
            f"6. **Track gain**: {t['gain_db']:+.2f} dB (chain gain {c['gain_db']:+.2f} dB)",""]
    L+=["## Master","","1. **Channel EQ / gain** to "+str(plan['master']['target_lufs'])+" LUFS (ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate))",
        f"2. **Limiter** ceiling {plan['master']['max_true_peak_db']} dBTP",""]
    return "\n".join(L)+"\n"
def _rms(a): return float(np.sqrt(np.mean(np.asarray(a,float)**2))) if a.size else 0.0
def _stem_files(d):
    p=Path(d)
    if p.is_dir(): return sorted([str(x) for x in p.iterdir() if x.suffix.lower() in {".wav",".flac",".aif",".aiff",".aifc"}])
    if p.is_file(): return [str(p)]
    raise MixerError(f"stems path not found: {d}")
def run_render(stems, out, sr=22050, plan_path=None, master_lufs=-14.0):
    outp=Path(out); outp.mkdir(parents=True, exist_ok=True)
    sr=int(sr)
    if plan_path:
        plan=json.loads(Path(plan_path).read_text()); validate_mix_plan(plan)
        sr=int(plan["sample_rate"]); master_lufs=float(plan["master"]["target_lufs"])
    else:
        plan=None
    files=_stem_files(stems)
    if not files: raise MixerError("no stems found")
    stems_data=[load_stem(f, target_sr=sr) for f in files]
    tracks=[]; processed=[]; names=[]; user_gains=[]
    for sd in stems_data:
        name=Path(sd.source_path).stem
        try: label,_conf=detect_instrument(sd.source_path)
        except Exception: label=name
        if plan:
            tr=next((t for t in plan["tracks"] if t["name"]==name), None)
            if tr is None: raise MixerError(f"plan has no track {name}")
            chain=validate_chain(tr["chain"]); gain=float(tr["gain_db"])
        else:
            chain=default_chain_for(label); gain=float(chain.get("gain_db",0.0))
        # Plan path: user gains (chain.gain_db from `mixer set` + top-level tracks[].gain_db) are
        # applied AFTER compute_balance, so balance ducking cannot re-level the edited track.
        # The chain is run with gain_db=0 here so the chain gain is not counted twice.
        if plan:
            user_gain=float(chain.get("gain_db",0.0))+gain
            y,_info=apply_chain(sd.audio, sr, dict(chain, gain_db=0.0))
        else:
            user_gain=0.0
            y,_info=apply_chain(sd.audio, sr, chain)
        processed.append(y); names.append(name); user_gains.append(user_gain)
        tracks.append({"name":name,"source":Path(sd.source_path).name,"detected_label":label,"chain":validate_chain(chain),"gain_db":gain})
    bal=compute_balance(processed)
    gains_db=bal.get("gains_db",[0.0]*len(processed))
    bus_ceiling=bal.get("bus_ceiling_dbfs",-1.0)
    # Bus ceiling scale is derived from the balance-only sum (user gains excluded), so the
    # ceiling does not cancel a user dB edit. User gain (chain + top-level) is applied on top.
    bal_mix=np.zeros_like(processed[0])
    for y,g in zip(processed,gains_db): bal_mix=bal_mix+y*(10**(float(g)/20.0))
    mx=float(np.max(np.abs(bal_mix))) if bal_mix.size else 0.0
    bus_scale=min(1.0, 10**(float(bus_ceiling)/20.0)/mx) if mx>0 else 1.0
    mix=np.zeros_like(processed[0])
    for y,g,u in zip(processed,gains_db,user_gains): mix=mix+y*(10**((float(g)+float(u))/20.0))
    mix=mix*bus_scale
    master_audio, minfo = master_mix(mix, sr, target_lufs=float(master_lufs), max_tp_db=float(plan["master"]["max_true_peak_db"]) if plan else -1.0)
    h1=write_wav(outp/"mix.wav", mix, sr); h2=write_wav(outp/"master.wav", master_audio, sr)
    final={"version":"1.0","sample_rate":sr,
        "tracks":tracks,
        "balance":{"gains_db":[float(x) for x in gains_db],"names":names,
            "shares":[float(x) for x in bal.get("shares",[])],
            "bus_ceiling_dbfs":float(bus_ceiling)},
        "master":{"target_lufs":float(master_lufs),"max_true_peak_db":float(plan["master"]["max_true_peak_db"]) if plan else -1.0,
            "loudness_model":"ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)",
            "achieved_lufs":minfo.get("achieved_lufs"),"achieved_true_peak_dbtp":minfo.get("achieved_true_peak_dbtp")},
        "loudness_model":"ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)"}
    validate_mix_plan(final)
    (outp/"mix-plan.json").write_text(json.dumps(final,sort_keys=True,indent=2)+"\n")
    (outp/"mix-plan.md").write_text(render_plan_markdown(final))
    print(f"mix.wav sha256 {h1}"); print(f"master.wav sha256 {h2}")
    print(json.dumps({"mix_wav":str(outp/'mix.wav'),"master_wav":str(outp/'master.wav'),"mix_plan_json":str(outp/'mix-plan.json'),"mix_plan_md":str(outp/'mix-plan.md')},sort_keys=True))
    return 0
def run_set(track, gain_db, plan_path=None):
    # Persist a gain edit into a mix-plan JSON: shifts tracks[].chain.gain_db by gain_db.
    path=Path(plan_path) if plan_path else Path("mix-plan.json")
    if not path.is_file():
        which="--file" if plan_path else "--plan"
        print(f"error: plan file not found: {path} (pass {which} FILE or run `mixer run` to create mix-plan.json)",file=sys.stderr); return 1
    try:
        plan=json.loads(path.read_text()); validate_mix_plan(plan)
    except (OSError, ValueError, MixerError) as e:
        print(f"error: cannot load plan {path}: {e}",file=sys.stderr); return 1
    tr=next((t for t in plan["tracks"] if t["name"]==track), None)
    if tr is None:
        print(f"error: plan {path} has no track {track}",file=sys.stderr); return 1
    before=float(tr["chain"]["gain_db"])
    tr["chain"]["gain_db"]=before+float(gain_db)
    try: validate_mix_plan(plan)
    except Exception as e:
        print(f"error: edit makes plan invalid: {e}",file=sys.stderr); return 1
    path.write_text(json.dumps(plan,sort_keys=True,indent=2)+"\n")
    print(f"{track}: requested {gain_db:+.2f} dB, chain gain {before:+.2f} -> {before+float(gain_db):+.2f} dB")
    print(f"applied {gain_db:+.2f} dB to {track} in {path}")
    return 0
def main(argv=None) -> int:
    p=argparse.ArgumentParser(prog="mixer",description="Phase-1 analysis core + phase2 CLI")
    sub=p.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("synth",help="generate a labelled session"); s.add_argument("--seed",type=int,default=0); s.add_argument("--out",required=True); s.add_argument("--sr",type=int,default=22050); s.add_argument("--duration",type=float,default=8.0)
    i=sub.add_parser("info",help="loader + descriptors for PATH"); i.add_argument("path")
    d=sub.add_parser("detect",help="detect_instrument for PATH"); d.add_argument("path")
    r=sub.add_parser("run",help="render mix+master+plan"); r.add_argument("--stems",required=True); r.add_argument("--out",required=True); r.add_argument("--sr",type=int,default=22050); r.add_argument("--plan",default=None); r.add_argument("--master-lufs",type=float,default=-14.0)
    st=sub.add_parser("set",help="applied gain check"); st.add_argument("--track",required=True); st.add_argument("--gain-db",type=float,required=True); st.add_argument("--plan","--file",dest="plan",default=None,help="mix-plan.json to edit (default ./mix-plan.json)")
    cp=sub.add_parser("cloud-preview",help="opt-in cloud cost preview (offline; estimate-only never uploads; without --estimate-only the mock provider is used in-process only)"); cp.add_argument("--track",required=True); cp.add_argument("--provider",default="mock",choices=["mock"]); cp.add_argument("--estimate-only",action="store_true",default=True); cp.add_argument("--send",action="store_true",help="opt-in: send to the injected mock transport (no real network)"); cp.add_argument("--consent",action="store_true",help="explicit consent, required when sending")
    rp=sub.add_parser("report",help="write a single offline interactive HTML report from a mix-plan JSON (no external URLs; open with file://)"); rp.add_argument("--plan",required=True,help="path to mix-plan.json"); rp.add_argument("--out",required=True,help="path to write the HTML report"); rp.add_argument("--title",default=None,help="optional title override")
    sv=sub.add_parser("serve",help="serve the report via stdlib http.server on localhost (127.0.0.1 only, no external deps)"); sv.add_argument("--plan",required=True,help="path to mix-plan.json"); sv.add_argument("--port",type=int,default=8000,help="TCP port to bind on 127.0.0.1"); sv.add_argument("--title",default=None,help="optional title override"); sv.add_argument("--api",action="store_true",help="serve the JSON API (serve_api) on 127.0.0.1 instead of the report")
    args=p.parse_args(argv)
    try:
        if args.cmd=="synth":
            manifest=generate_session(args.seed,args.out,sr=args.sr,duration=args.duration); print(json.dumps(manifest,sort_keys=True,indent=2)); return 0
        if args.cmd=="info":
            stem=load_stem(args.path); desc=reference_descriptors(stem); print(json.dumps({"path":stem.source_path,"sample_rate":stem.sample_rate,"channels":stem.channels,"duration":stem.duration,"descriptors":desc},sort_keys=True,indent=2)); return 0
        if args.cmd=="detect":
            label,conf=detect_instrument(Path(args.path)); print(json.dumps({"path":str(args.path),"label":label,"confidence":round(conf,6)},sort_keys=True,indent=2)); return 0
        if args.cmd=="run": return run_render(args.stems,args.out,sr=args.sr,plan_path=args.plan,master_lufs=args.master_lufs)
        if args.cmd=="set": return run_set(args.track,args.gain_db,plan_path=args.plan)
        if args.cmd=="cloud-preview":
            from .cloud import MockTransport, cloud_preview
            stem=load_stem(args.track)
            audio=np.ascontiguousarray(stem.audio,dtype=np.float32)
            if audio.ndim==2: audio=audio[:,0]
            do_send=bool(getattr(args,"send",False))
            if do_send:
                result=cloud_preview(audio.tobytes(),
                    name=Path(args.track).name,
                    sample_rate=int(stem.sample_rate),
                    duration_s=float(stem.duration),
                    consent=bool(args.consent),
                    transport=MockTransport(),
                    estimate_only=False)
                print(json.dumps({"track":Path(args.track).name,"provider":result["provider"],"sent":result["sent"],"estimate":result["estimate"],"charge":result["charge"]},sort_keys=True,indent=2))
            else:
                result=cloud_preview(audio.tobytes(),
                    name=Path(args.track).name,
                    sample_rate=int(stem.sample_rate),
                    duration_s=float(stem.duration),
                    estimate_only=True)
                print(json.dumps({"track":Path(args.track).name,"provider":result["provider"],"provider_requested":args.provider,"cloud_enabled":False,"estimate_only":True,"sent":False,"estimate":result["estimate"],"charge":None,"within_cap":result["within_cap"],"payload_bytes":result["payload_bytes"],"sha256":result["sha256"]},sort_keys=True,indent=2))
            return 0
        if args.cmd=="report":
            from .report import write_report
            write_report(args.plan,args.out,title=args.title)
            print(f"report written: {args.out}"); return 0
        if args.cmd=="serve":
            if args.api:
                from .serve_api import start_server
                srv=start_server(args.port); print("serving API on http://127.0.0.1:%d"%srv.server_address[1], flush=True); srv.serve_forever(); return 0
            from .report import serve as serve_report
            return serve_report(args.plan,port=args.port,title=args.title)
    except (LoaderError,MixerError,ValueError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 1
    return 1
if __name__=="__main__": raise SystemExit(main())
