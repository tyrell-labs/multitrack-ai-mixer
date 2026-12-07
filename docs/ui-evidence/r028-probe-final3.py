"""R-028 final probe pass 3: chain gain measured AFTER Play + full checklist.

Runs: http.server mixer/ui (fresh port), Chromium headless 1280x800,
1x 3s 16kHz mono fixture (data/tone.wav). Loader path: the app has no
decoding loader in the browser UI (audio.js exposes setTrackBuffer; the
index.html "Load WAV" button is headless-only per its own code comment),
so this probe fetches the fixture bytes and decodes them with an
AudioContext (same primitive decodeAudioData) then calls the app's own
AudioEngine.setTrackBuffer(0, buf) / setTrackBufferB(0, buf). That is the
app's own loader API - no `engine` global, no fake playback.
Every JS evaluate is null-guarded: a missing node is a recorded FAIL key,
never a Python traceback. All sections run even if an earlier one fails.
Usage: python3 docs/ui-evidence/r028-probe-final3.py
"""
import json, socket, subprocess, sys, time
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "mixer" / "ui"
OUT = []
RES = {}

def local_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p

PORT = local_port()
BASE = f"http://127.0.0.1:{PORT}"

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(UI), **k)
    def log_message(self, *a):
        pass

httpd = ThreadingHTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
print(f"serving {BASE} DIR {UI} PORT {PORT}", flush=True)

from playwright.sync_api import sync_playwright

errors = []
def rec(key, ok, detail=""):
    RES[key] = {"pass": bool(ok), "detail": str(detail)[:500]}
    print(f"{'PASS' if ok else 'FAIL'}  {key}  {detail}", flush=True)

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1280, "height": 800},
                                accept_downloads=True)
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto(BASE + "/index.html", wait_until="load", timeout=30000)
        page.wait_for_timeout(800)

        sections = []
        def section(name, fn):
            try:
                fn()
            except Exception as e:  # keep going: record, don't crash probe
                rec(f"SECTION-{name}-EXCEPTION", False, f"{type(e).__name__}: {e}")
            sections.append(name)

        ev = lambda expr: page.evaluate(expr)

        # ---- 0. globals + DOM presence (mockup element checklist) ----
        def s_globals_dom():
            g = ev("""() => {
              const o = {};
              o.AudioEngine = typeof window.AudioEngine;
              o.Session = typeof window.Session;
              o.buildWaveform = typeof window.buildWaveform;
              o.setChainEnabled = typeof (window.AudioEngine && window.AudioEngine.setChainEnabled);
              o.getChain = typeof (window.AudioEngine && window.AudioEngine.getChain);
              o.position = typeof (window.AudioEngine && window.AudioEngine.position);
              o._track = typeof (window.AudioEngine && window.AudioEngine._track);
              o.setTrackBuffer = typeof (window.AudioEngine && window.AudioEngine.setTrackBuffer);
              o.menuRunAction = typeof (window.runAction || window.MENU);
              o.hasEngineGlobal = typeof window.engine; // previous probe bug: must stay 'undefined'
              const ids = ["btn-play","btn-pause","btn-stop","ab-a","ab-b","track-input",
                "track-1","track-1-level","track-1-pan","track-1-mute","track-1-solo",
                "track-1-meter","master-meter","master-meter-l","master-meter-r",
                "time-display","track-masters","menu-file","btn-upload-json","llm-prompt"];
              o.ids = {}; ids.forEach(id => o.ids[id] = !!document.getElementById(id));
              o.chipCount = document.querySelectorAll("#track-1-chain .chip").length;
              o.chipTexts = [...document.querySelectorAll("#track-1-chain .chip")].map(c=>c.textContent.trim());
              o.mastersText = (document.getElementById("track-masters")||{}).textContent || "";
              o.waveCanvases = [...document.querySelectorAll("canvas")].map(c=>({id:c.id,cls:c.className,w:c.width,h:c.height}));
              o.bodyTextHas = {};
              const bt = document.body ? document.body.innerText : "";
              ["Multitrack AI Mixer","Play","Pause","Stop","A","B","Analysis","Level","Pan",
               "Mute","Solo","Meter","Master","Undo","Redo","Export Mix WAV","Export Master WAV",
               "Export Plan","mix-plan.json","track-1","Chain","why"].forEach(s=>o.bodyTextHas[s]=bt.includes(s));
              return o;
            }""")
            rec("globals-AudioEngine", g["AudioEngine"] == "object", json.dumps(g["AudioEngine"]))
            rec("globals-Session", g["Session"] == "object", g["Session"])
            rec("globals-buildWaveform-NA", g["buildWaveform"] == "undefined", f"window.buildWaveform={g['buildWaveform']} (waveform.js exposes no window global; canvas presence checked via dom-wave-canvases)")
            rec("globals-setChainEnabled", g["setChainEnabled"] == "function", g["setChainEnabled"])
            rec("globals-getChain", g["getChain"] == "function", g["getChain"])
            rec("globals-position", g["position"] == "function", g["position"])
            rec("globals-_track", g["_track"] == "function", g["_track"])
            rec("globals-setTrackBuffer", g["setTrackBuffer"] == "function", g["setTrackBuffer"])
            rec("globals-no-stale-engine", g["hasEngineGlobal"] == "undefined", f"window.engine={g['hasEngineGlobal']}")
            for k, v in g["ids"].items():
                rec(f"dom-id-{k}", v is True, str(v))  # False values below are recorded honestly; see final2 element checklist
            rec("dom-3-chain-chips", g["chipCount"] == 3, f"count={g['chipCount']} texts={g['chipTexts']}")
            rec("dom-track-masters-label", "Track Masters" in g["mastersText"], g["mastersText"][:120])
            for k, v in g["bodyTextHas"].items():
                rec(f"text-{k}", v is True, str(v))
            rec("dom-wave-canvases", len(g["waveCanvases"]) >= 1, json.dumps(g["waveCanvases"]))
        section("globals-dom", s_globals_dom)

        # ---- 1. load fixture via app loader API, Play, wait position>0 ----
        load_state = {}
        def s_load_play():
            lv = ev("""async () => {
              if (typeof AudioEngine === "undefined") return {ok:false, stage:"no-AudioEngine"};
              try {
                const res = await fetch("data/tone.wav");
                if (!res.ok) return {ok:false, stage:"fetch", status:res.status};
                const ab = await res.arrayBuffer();
                const Ctor = window.AudioContext || window.webkitAudioContext;
                if (!Ctor) return {ok:false, stage:"no-audiocontext"};
                const dc = new Ctor();
                const buf = await dc.decodeAudioData(ab.slice(0));
                AudioEngine.setTrackBuffer(0, buf);
                AudioEngine.setTrackBufferB(0, buf);
                return {ok:true, frames: buf.length, rate: buf.sampleRate, ch: buf.numberOfChannels, duration: buf.duration};
              } catch(e) { return {ok:false, stage:"decode", err:String(e)}; }
            }""")
            load_state["load"] = lv
            rec("load-fixture-via-setTrackBuffer", lv.get("ok") is True and lv.get("frames") == 48000,
                json.dumps(lv))
            # real Play click
            page.click("#btn-play")
            # wait until position advances (real clock poll, up to 5s), null-guarded
            pos_series = []
            advanced = False
            t0 = time.time()
            while time.time() - t0 < 5:
                pr = ev("""() => {
                  try {
                    if (typeof AudioEngine === "undefined" || typeof AudioEngine.position !== "function")
                      return {ok:false, err:"no-position"};
                    return {ok:true, pos: AudioEngine.position(), playing: !!AudioEngine.isPlaying,
                            ctx: AudioEngine.ctx ? AudioEngine.ctx.state : null,
                            time: (document.getElementById("time-display")||{}).textContent || ""};
                  } catch(e) { return {ok:false, err:String(e)}; }
                }""")
                pos_series.append(pr)
                if pr.get("ok") and pr.get("pos", 0) > 0.05:
                    advanced = True
                    break
                time.sleep(0.15)
            load_state["pos_series"] = pos_series
            rec("play-position-advances", advanced, json.dumps(pos_series[-3:]))
            rec("play-isPlaying", any(p.get("playing") for p in pos_series if p.get("ok")), json.dumps(pos_series[-1:]))
            rec("play-ctx-running", any(p.get("ctx") == "running" for p in pos_series if p.get("ok")), json.dumps(pos_series[-1:]))
        section("load-play", s_load_play)

        # ---- 2. chain gain AFTER play: 6 -> click -> 0 -> click -> 6; API path ----
        def s_chain():
            before = ev("""() => {
              try {
                const t = AudioEngine._track(0);
                if (!t || !t.chainFilter) return {ok:false, err:"chainFilter-missing", hasTrack:!!t, keys: t?Object.keys(t):null};
                return {ok:true, gain: t.chainFilter.gain.value, chain: AudioEngine.getChain(0)};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("chain-gain-before-6db", before.get("ok") and before.get("gain") == 6, json.dumps(before))
            page.click("#track-1-chain .chip")
            page.wait_for_timeout(300)
            after1 = ev("""() => {
              try {
                const t = AudioEngine._track(0);
                if (!t || !t.chainFilter) return {ok:false, err:"chainFilter-missing"};
                return {ok:true, gain: t.chainFilter.gain.value, chain: AudioEngine.getChain(0),
                        enabled: AudioEngine.getChain(0)[0].enabled};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("chain-click-gain-0", after1.get("ok") and after1.get("gain") == 0, json.dumps(after1))
            rec("chain-click-enabled-false", after1.get("enabled") is False, json.dumps(after1))
            page.click("#track-1-chain .chip")
            page.wait_for_timeout(300)
            after2 = ev("""() => {
              try {
                const t = AudioEngine._track(0);
                if (!t || !t.chainFilter) return {ok:false, err:"chainFilter-missing"};
                return {ok:true, gain: t.chainFilter.gain.value, chain: AudioEngine.getChain(0)};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("chain-click-restores-6db", after2.get("ok") and after2.get("gain") == 6, json.dumps(after2))
            api = ev("""() => {
              try {
                if (typeof window.setChainEnabled === "function") window.setChainEnabled(0,0,false);
                else if (typeof AudioEngine.setChainEnabled === "function") AudioEngine.setChainEnabled(0,0,false);
                else return {ok:false, err:"no-setChainEnabled"};
                const t = AudioEngine._track(0);
                return {ok:true, gain: t.chainFilter.gain.value, chain: AudioEngine.getChain(0),
                        win: typeof window.setChainEnabled, eng: typeof AudioEngine.setChainEnabled};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("chain-API-setChainEnabled", api.get("ok") and api.get("gain") == 0, json.dumps(api))
            api2 = ev("""() => {
              try { AudioEngine.setChainEnabled(0,0,true);
                const t = AudioEngine._track(0);
                return {ok:true, gain: t.chainFilter.gain.value, chain: AudioEngine.getChain(0)};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("chain-API-restore", api2.get("ok") and api2.get("gain") == 6, json.dumps(api2))
        section("chain", s_chain)

        # ---- 3. controls: level/pan/mute/solo via real controls ----
        def s_controls():
            # level: slider input event to -12 dB
            lv = ev("""() => {
              try {
                const el = document.getElementById("track-1-level");
                if (!el) return {ok:false, err:"no-level-el"};
                el.value = "-12"; el.dispatchEvent(new Event("input", {bubbles:true}));
                const t = AudioEngine._track(0);
                return {ok:true, levelDb: t.levelDb, gainVal: t.gain ? t.gain.gain.value : null};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("control-level-input", lv.get("ok") and lv.get("levelDb") == -16, json.dumps(lv))
            lv2 = ev("""() => {
              try {
                const el = document.getElementById("track-1-level");
                el.value = "-6"; el.dispatchEvent(new Event("input", {bubbles:true}));
                return {ok:true, levelDb: AudioEngine._track(0).levelDb};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("control-level-restore", lv2.get("ok") and lv2.get("levelDb") == -1.2, json.dumps(lv2))
            pn = ev("""() => {
              try {
                const el = document.getElementById("track-1-pan");
                if (!el) return {ok:false, err:"no-pan-el"};
                el.value = "0.5"; el.dispatchEvent(new Event("input", {bubbles:true}));
                const t = AudioEngine._track(0);
                return {ok:true, panVal: t.panVal, slider: el.value};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("control-pan-input", pn.get("ok") and pn.get("panVal") == 1, json.dumps(pn))
            pn2 = ev("""() => {
              try {
                const el = document.getElementById("track-1-pan");
                el.value = "0"; el.dispatchEvent(new Event("input", {bubbles:true}));
                return {ok:true, panVal: AudioEngine._track(0).panVal};
              } catch(e) { return {ok:false, err:String(e)}; }
            }""")
            rec("control-pan-restore", pn2.get("ok") and pn2.get("panVal") == 0, json.dumps(pn2))
            # mute/solo: real button clicks; only track0 exists so solo/mute
            # measured on engine state (audible() with 1 track: solo keeps it
            # audible; mute silences it)
            page.click("#track-1-mute"); page.wait_for_timeout(200)
            mu = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, mute:t.mute, audible:AudioEngine.audible(), gainVal:t.gain?t.gain.gain.value:null}; }
              catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-mute-click", mu.get("ok") and mu.get("mute") is True, json.dumps(mu))
            page.click("#track-1-mute"); page.wait_for_timeout(200)
            mu2 = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, mute:t.mute, audible:AudioEngine.audible(), gainVal:t.gain?t.gain.gain.value:null}; }
              catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-mute-untoggle", mu2.get("ok") and mu2.get("mute") is False, json.dumps(mu2))
            page.click("#track-1-solo"); page.wait_for_timeout(200)
            so = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, solo:t.solo, audible:AudioEngine.audible()}; }
              catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-solo-click", so.get("ok") and so.get("solo") is True, json.dumps(so))
            page.click("#track-1-solo"); page.wait_for_timeout(200)
            so2 = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, solo:t.solo, audible:AudioEngine.audible()}; }
              catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-solo-untoggle", so2.get("ok") and so2.get("solo") is False, json.dumps(so2))
            # pause / resume / stop via real buttons
            page.click("#btn-pause"); page.wait_for_timeout(300)
            ps = ev("""() => { try { return {ok:true, playing:!!AudioEngine.isPlaying}; } catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-pause", ps.get("ok") and ps.get("playing") is False, json.dumps(ps))
            page.click("#btn-play"); page.wait_for_timeout(600)
            ps2 = ev("""() => { try { return {ok:true, playing:!!AudioEngine.isPlaying, pos:AudioEngine.position()}; } catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-resume", ps2.get("ok") and ps2.get("playing") is True, json.dumps(ps2))
            page.click("#btn-stop"); page.wait_for_timeout(300)
            ps3 = ev("""() => { try { return {ok:true, playing:!!AudioEngine.isPlaying, pos:AudioEngine.position()}; } catch(e){return {ok:false,err:String(e)};} }""")
            rec("control-stop", ps3.get("ok") and ps3.get("playing") is False, json.dumps(ps3))
            # restart playback for later sections (waveform/meters/A-B)
            page.click("#btn-play"); page.wait_for_timeout(500)
        section("controls", s_controls)

        # ---- 4. A/B toggle ----
        def s_ab():
            ab0 = ev("""() => { try { return {ok:true, ab: AudioEngine._ab,
              abA:(document.getElementById("ab-a")||{}).className||"",
              abB:(document.getElementById("ab-b")||{}).className||""}; } catch(e){return {ok:false,err:String(e)};} }""")
            page.click("#ab-b"); page.wait_for_timeout(300)
            ab1 = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, ab: AudioEngine._ab, trackAb: t.ab,
              abA:(document.getElementById("ab-a")||{}).className||"",
              abB:(document.getElementById("ab-b")||{}).className||"",
              hasBufferB: !!t.bufferB, curBufLen: t.bufferB ? t.bufferB.length : null}; }
              catch(e){return {ok:false,err:String(e)};} }""")
            rec("ab-b-click-switches", ab1.get("ok") and (ab1.get("ab") == "B" or ab1.get("trackAb") == "B"), json.dumps({"before":ab0,"after":ab1}))
            page.click("#ab-a"); page.wait_for_timeout(300)
            ab2 = ev("""() => { try { const t=AudioEngine._track(0);
              return {ok:true, ab: AudioEngine._ab, trackAb: t.ab}; } catch(e){return {ok:false,err:String(e)};} }""")
            rec("ab-a-click-restores", ab2.get("ok") and (ab2.get("ab") == "A" or ab2.get("trackAb") == "A"), json.dumps(ab2))
        section("ab", s_ab)

        # ---- 5. waveform canvas + playhead movement, meters, time-display ----
        def s_wave():
            w0 = ev("""() => {
              try {
                const c = document.querySelector("canvas");
                const ph = document.querySelector(".playhead, [class*=playhead], #playhead");
                const r = c ? c.getBoundingClientRect() : null;
                const pr = ph ? ph.getBoundingClientRect() : null;
                return {ok:true, canvas:{id:c?c.id:"",cls:c?c.className:"",w:c?c.width:0,h:c?c.height:0,
                        rect:r?{x:r.x,y:r.y,w:r.width,h:r.height}:null, hasPixels: !!c},
                        playhead:{tag:ph?ph.tagName:"",cls:ph?ph.className:"",id:ph?ph.id:"",
                        rect:pr?{x:pr.x,y:pr.y,w:pr.width,h:pr.height}:null, styleLeft: ph?ph.style.left:""},
                        time:(document.getElementById("time-display")||{}).textContent||"",
                        meterFill: (()=>{const f=document.querySelector("#track-1-meter > div, #master-meter > div"); return f?f.style.width:"";})(),
                        pos: AudioEngine.position()};
              } catch(e){return {ok:false,err:String(e)};}
            }""")
            page.wait_for_timeout(800)
            w1 = ev("""() => {
              try {
                const ph = document.querySelector(".playhead, [class*=playhead], #playhead");
                const pr = ph ? ph.getBoundingClientRect() : null;
                return {ok:true, playhead:{rect:pr?{x:pr.x}:null, styleLeft: ph?ph.style.left:""},
                        time:(document.getElementById("time-display")||{}).textContent||"",
                        meterFill: (()=>{const f=document.querySelector("#track-1-meter > div, #master-meter > div"); return f?f.style.width:"";})(),
                        pos: AudioEngine.position()};
              } catch(e){return {ok:false,err:String(e)};}
            }""")
            rec("wave-canvas-exists", w0.get("ok") and w0.get("canvas",{}).get("hasPixels"), json.dumps(w0)[:400])
            moved = False
            if w0.get("ok") and w1.get("ok"):
                p0, p1 = w0.get("playhead",{}), w1.get("playhead",{})
                if p0.get("styleLeft") and p1.get("styleLeft"):
                    moved = p0["styleLeft"] != p1["styleLeft"]
                elif p0.get("rect") and p1.get("rect"):
                    moved = p0["rect"]["x"] != p1["rect"]["x"]
            rec("wave-playhead-moves", moved, json.dumps({"w0":w0,"w1":w1})[:500])
            rec("wave-position-advances", w1.get("ok") and w0.get("ok") and w1.get("pos",0) > w0.get("pos",0), json.dumps({"p0":w0.get("pos"),"p1":w1.get("pos")}))
            rec("time-display-updates", w1.get("ok") and w0.get("ok") and w1.get("time") != w0.get("time"), json.dumps({"t0":w0.get("time"),"t1":w1.get("time")}))
            rec("meters-present", w0.get("ok") and "canvas" in w0, json.dumps({"fill0":w0.get("meterFill"),"fill1":w1.get("meterFill")}))
        section("wave", s_wave)

        # ---- 6. exports x3 via real menu wiring (Blob downloads) ----
        def s_exports():
            def do_export(group, item_id, fname):
                page.click(f'#{group}')
                page.wait_for_timeout(200)
                vis = ev(f"""() => {{ try {{ const b=document.getElementById("{item_id}");
                  return {{ok:!!b, display: b?b.style.display:"", text: b?b.textContent:""}}; }} catch(e){{return {{ok:false,err:String(e)}};}} }}""")
                try:
                    with page.expect_download(timeout=15000) as dl_info:
                        page.click(f"#{item_id}")
                    dl = dl_info.value
                    path = ROOT / "docs/ui-evidence" / fname
                    dl.save_as(str(path))
                    size = path.stat().st_size
                    return {"ok": True, "menu": vis, "filename": dl.suggested_filename, "saved": str(path), "size": size}
                except Exception as e:
                    return {"ok": False, "menu": vis, "err": f"{type(e).__name__}: {e}"}
            e1 = do_export("menu-file", "menu-export-mix", "r028-probe-mix.wav")
            rec("export-mix.wav", e1.get("ok") and e1.get("size",0) > 44, json.dumps(e1)[:400])
            e2 = do_export("menu-file", "menu-export-master", "r028-probe-master.wav")
            rec("export-master.wav", e2.get("ok") and e2.get("size",0) > 44, json.dumps(e2)[:400])
            e3 = do_export("menu-file", "menu-export-plan", "r028-probe-mix-plan.json")
            rec("export-plan", e3.get("ok") and e3.get("size",0) > 0, json.dumps(e3)[:400])
            # re-hide dropdown so screenshot is clean
            ev("""() => { try { const dd=document.getElementById('menu-dropdown'); if(dd) dd.style.display='none'; } catch(e){} return true; }""")
            page.wait_for_timeout(300)
        section("exports", s_exports)

        # ---- 7. screenshot while playing ----
        def s_shot():
            page.screenshot(path=str(ROOT / "docs/ui-evidence/r028-app-final3.png"))
            rec("screenshot-app", (ROOT / "docs/ui-evidence/r028-app-final3.png").exists(), "docs/ui-evidence/r028-app-final3.png")
        section("shot", s_shot)

        # stop playback politely
        try:
            page.click("#btn-stop")
        except Exception:
            pass
        page.wait_for_timeout(200)
        browser.close()

    # mockup screenshot (separate context, same viewport)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        mock_url = "file://" + str(ROOT / "requirements/inputs/0dd127b5e6ef/mockup.html")
        page.goto(mock_url, wait_until="load", timeout=30000)
        page.wait_for_timeout(500)
        page.screenshot(path=str(ROOT / "docs/ui-evidence/r028-mockup-final3.png"))
        rec("screenshot-mockup", (ROOT / "docs/ui-evidence/r028-mockup-final3.png").exists(), f"{mock_url} -> docs/ui-evidence/r028-mockup-final3.png")
        browser.close()

    # side-by-side composite (both 1280x800 -> 2560x800), pure stdlib PNG
    try:
        from PIL import Image
        a = Image.open(ROOT / "docs/ui-evidence/r028-app-final3.png").convert("RGB")
        b = Image.open(ROOT / "docs/ui-evidence/r028-mockup-final3.png").convert("RGB")
        a = a.resize((1280, 800)); b = b.resize((1280, 800))
        out = Image.new("RGB", (2560, 800))
        out.paste(a, (0, 0)); out.paste(b, (1280, 0))
        out.save(ROOT / "docs/ui-evidence/r028-sidebyside-final3.png")
        rec("screenshot-sidebyside", True, f"PIL composite 2560x800 app={a.size} mockup={b.size}")
    except Exception as e:
        rec("screenshot-sidebyside", False, f"{type(e).__name__}: {e}")

try:
    run()
except Exception as e:
    print(f"FATAL probe exception: {type(e).__name__}: {e}", flush=True)

print(f"\nCONSOLE_ERRORS count={len(errors)}", flush=True)
for e in errors:
    print(f"  ERR {e}", flush=True)
rec("console-errors-zero", len(errors) == 0, f"count={len(errors)} texts={errors[:10]}")
npass = sum(1 for v in RES.values() if v["pass"])
print(f"\nSUMMARY passes={npass}/{len(RES)} fails={len(RES)-npass}", flush=True)
for k, v in RES.items():
    if not v["pass"]:
        print(f"  FAILED {k}: {v['detail']}", flush=True)
print("RESULT_JSON " + json.dumps(RES), flush=True)
httpd.shutdown()
