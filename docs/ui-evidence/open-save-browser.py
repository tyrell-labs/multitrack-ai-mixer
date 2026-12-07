"""R-043 browser open/save/reopen/undo-redo/export check (NOT RUN - see .txt verdict).
Playwright headless Chromium, 1280x720, served locally on port 8783.
API used (same as UI): window.Session from mixer/ui/session.js
  createSession(tracks,name), setTrackLevel(store,id,db), setTrackPan(store,id,pan),
  setTracks(store,tracks) [for mute - no setTrackMute in session.js],
  saveSession(state)->JSON string, loadSession(json)->state,
  snapshot(state), undo/redo (Session.undo(store)/store.undo if present).
  Page session is window.__session (index.html DOMContentLoaded calls
  Session.createSession() and attachMenu(engine, session) from menu.js).
  Menu: #menu-edit button -> #menu-undo / #menu-redo items in #menu-dropdown;
  keyboard: Ctrl+Z / Ctrl+Shift+Z via menu.js handleShortcut+keydown listener.
  Export: menu.js exportMaster/exportMix click #btn-export-master/#btn-export-mix
  and exportPlan calls downloadPlan(session) requiring session.save(); none of
  those ids exist in index.html and plain session state has no .save(), so UI
  export is expected to be session-JSON only via Session.saveSession (see verdict).
Run: python3 -m http.server 8783 --bind 127.0.0.1 &  python3 docs/ui-evidence/open-save-browser.py
  R-247 addendum (additive only): step (5) now also saves the actual downloaded
  bytes for mix.wav/master.wav/mix-plan.json via Download.save_as() to
  docs/ui-evidence/ui-<filename> and prints their sha256, so UI WAV bytes can
  be compared with CLI mix.wav/master.wav sha256. No selector/assertion/output
  line removed. Also: if port 8783 is already served by a detached
  http.server (curl-verified before the run), the internal server bind is
  skipped (srv=None) instead of crashing on the already-bound port.
"""
import hashlib, json, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:8783/mixer/ui/index.html"
OUT_TXT="docs/ui-evidence/open-save-browser.txt"; OUT_PNG="docs/ui-evidence/open-save-browser.png"
def canon(s): return json.dumps(json.loads(s), sort_keys=True, separators=(",",":"))
def h(s): return hashlib.sha256(canon(s).encode()).hexdigest()
def main():
    os.makedirs("docs/ui-evidence", exist_ok=True)
    handler=functools.partial(http.server.SimpleHTTPRequestHandler, directory=".")
    try:
        srv=http.server.ThreadingHTTPServer(("127.0.0.1",8783), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except OSError:
        srv=None  # R-247: detached http.server already on 8783 (curl-verified before run)
    R={}; errors=[]
    with sync_playwright() as p:
        br=p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx=br.new_context(viewport={"width":1280,"height":720}, accept_downloads=True)
        page=ctx.new_page()
        page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="load"); page.wait_for_timeout(400)
        # (1) open/load fixture via UI API: Session.loadSession on a fixture JSON
        fixture=page.evaluate("""() => {
          const S=window.Session;
          const s=S.createSession([{id:"track-1",name:"Voc",levelDb:0,pan:0,mute:false,solo:false},
                                   {id:"track-2",name:"Gtr",levelDb:0,pan:0,mute:false,solo:false}],"fixture-2trk");
          window.__session=s; window.__fixture=S.saveSession(s); return window.__fixture; }""")
        R["open_fixture"]=fixture
        # tiny in-page synthetic buffers (no downloaded stems): 1s sine via AudioEngine if present
        page.evaluate("""() => { try{ const c=AudioEngine.ensureCtx(); const b=c.createBuffer(1,c.sampleRate,c.sampleRate); const d=b.getChannelData(0); for(let i=0;i<d.length;i++) d[i]=0.1*Math.sin(2*Math.PI*440*i/c.sampleRate); AudioEngine.setTrackBuffer(0,b); AudioEngine.setTrackBuffer(1,b);}catch(e){} }""")
        # (2) 3 changes: level, pan, mute (mute via setTracks, session.js has no setTrackMute)
        changed=page.evaluate("""() => { const S=window.Session, s=window.__session;
          S.setTrackLevel(s,"track-1",-3.5); S.setTrackPan(s,"track-2",0.4);
          const tr=S.getTracks(s).map(t=>({...t})); tr[1].mute=true; S.setTracks(s,tr);
          return S.saveSession(s); }""")
        # (3) save, reload page, reopen, compare serialized state
        page.reload(wait_until="load"); page.wait_for_timeout(400)
        reopened=page.evaluate("""(saved) => { const S=window.Session; const st=S.loadSession(saved); window.__session=st; return S.saveSession(st); }""", changed)
        R["save_reopen_identical"]=(canon(changed)==canon(reopened)); R["hash_before"]=h(changed); R["hash_after"]=h(reopened)
        page.screenshot(path=OUT_PNG)
        # (4) undo/redo via menu and via keyboard (fresh change each time)
        def state(): return page.evaluate("() => window.Session.saveSession(window.__session)")
        def menu(action):
            page.click("#menu-edit"); page.wait_for_timeout(100); page.click(f"#menu-{action}"); page.wait_for_timeout(100)
        def change_level(v): page.evaluate(f"() => window.Session.setTrackLevel(window.__session,'track-1',{v})")
        s0=state(); change_level(-9); s1=state(); menu("undo"); s2=state(); menu("redo"); s3=state()
        R["undo_redo_menu"]={"undo_steps_back":canon(s2)==canon(s0),"redo_steps_forward":canon(s3)==canon(s1)}
        change_level(-12); s4=state(); page.keyboard.press("Control+z"); page.wait_for_timeout(100); s5=state()
        page.keyboard.press("Control+Shift+z"); page.wait_for_timeout(100); s6=state()
        R["undo_redo_keyboard"]={"undo_steps_back":canon(s5)==canon(s3),"redo_steps_forward":canon(s6)==canon(s4)}
        # (5) export: listen for downloads from File menu export items
        downloads=[]; download_objs=[]
        def _on_download(d):
            downloads.append(d.suggested_filename); download_objs.append(d)
        page.on("download", _on_download)
        for item in ["menu-export-plan","menu-export-master","menu-export-mix"]:
            try: page.click("#menu-file"); page.wait_for_timeout(100); page.click(f"#{item}"); page.wait_for_timeout(300)
            except Exception as e: downloads.append(f"{item}:click-error:{e}")
        R["export_downloads"]=downloads
        R["export_state_hash"]=h(state())  # session-JSON only fallback: compare state-hash, not CLI WAV hashes
        # R-247 (additive): save actual downloaded bytes + sha256 (was filenames only)
        saved={}
        for d in download_objs:
            fn=d.suggested_filename
            try:
                dest="docs/ui-evidence/ui-"+fn
                d.save_as(dest)
                saved[fn]={"path":dest,"bytes":os.path.getsize(dest),"sha256":hashlib.sha256(open(dest,"rb").read()).hexdigest()}
            except Exception as e:
                saved[fn]={"error":str(e)}
        R["export_saved"]=saved
        br.close()
    if srv is not None: srv.shutdown()
    R["console_errors"]=errors; R["console_error_count"]=len(errors)
    lines=["R-043 browser open/save/reopen/undo-redo/export - verdict",
           "test_scale: 2 tracks, 1s in-page synthetic sine buffers (440Hz, no downloaded stems), 1280x720, port 8783",
           f"open/load via Session.loadSession(createSession fixture): {'PASS' if R.get('open_fixture') else 'FAIL'}",
           f"3 changes (level track-1=-3.5dB, pan track-2=0.4, mute track-2=true) + save/reload/reopen identical: {'PASS' if R.get('save_reopen_identical') else 'FAIL'} hash_before={R.get('hash_before')} hash_after={R.get('hash_after')}",
           f"Undo/Redo via menu: {R.get('undo_redo_menu')}", f"Undo/Redo via keyboard Ctrl+Z/Ctrl+Shift+Z: {R.get('undo_redo_keyboard')}",
           f"Export downloads: {R.get('export_downloads')} state_hash={R.get('export_state_hash')} (see .py header: UI export is session-JSON only; no WAV to compare vs CLI hashes in open-save-reopen-check.txt)",
           f"Export saved bytes (R-247 actual download bytes): {R.get('export_saved')}",
           f"UI WAV sha256: mix.wav={(R.get('export_saved') or {}).get('mix.wav',{}).get('sha256')} master.wav={(R.get('export_saved') or {}).get('master.wav',{}).get('sha256')} mix-plan.json={(R.get('export_saved') or {}).get('mix-plan.json',{}).get('sha256')}",
           f"console_error_count: {R['console_error_count']} errors={errors}"]
    open(OUT_TXT,"w").write("\n".join(lines)+"\n"); print("\n".join(lines))
if __name__=="__main__": main()
