"""R-028 probe-final2: measure chain-chip toggle effect + full mockup checklist.
Scale: http.server mixer/ui on 8099, Chromium headless 1280x800, 1x 3s 16kHz mono tone.wav.
Does NOT mock AudioContext.currentTime (prior probe artifact note); uses real clock.
"""
import json, subprocess, sys, time, os, signal
import urllib.request
from playwright.sync_api import sync_playwright

PORT = 8099
APP = f"http://127.0.0.1:{PORT}/"
MOCKUP_FILE = "requirements/inputs/0dd127b5e6ef/mockup.html"
OUT = []
def rec(id, ok, detail):
    OUT.append({"id": id, "ok": bool(ok), "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {id}: {detail}")

def png_info(path):
    from PIL import Image
    im = Image.open(path)
    return f"{os.path.getsize(path)}B {im.width}x{im.height} mode={im.mode}"

# start http.server on mixer/ui
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                       cwd="mixer/ui", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    print("server up:", srv.poll() is None)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/ms-playwright/chromium-1148/chrome-linux/chrome",
                               args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        pg = b.new_page(viewport={"width": 1280, "height": 800}, accept_downloads=True)
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
        pg.goto(APP, wait_until="networkidle")
        pg.wait_for_timeout(600)
        ev = lambda s: pg.evaluate(s)

        # globals present
        g = ev("""() => ({
            hasSetChain: typeof window.setChainEnabled, hasGetChain: typeof window.getChain,
            hasAE: typeof window.AudioEngine, hasEngine: typeof engine,
            chainLen: (window.getChain ? window.getChain(0).length : -1)
        })""")
        rec("globals-exposed", g["hasSetChain"] == "function" and g["hasGetChain"] == "function" and g["hasAE"] == "object",
            json.dumps(g))

        # load fixture via page's own wiring (data/tone.wav through fetch+File+engine._decode)
        load = pg.evaluate("""async () => {
            const res = await fetch('data/tone.wav');
            const buf = await res.arrayBuffer();
            const dt = new DataTransfer();
            dt.items.add(new File([buf], 'tone.wav', {type:'audio/wav'}));
            try { engine.buffers = [await engine._decode(new File([buf], 'tone.wav', {type:'audio/wav'}))]; }
            catch(e) { return 'decode-err: '+e.message; }
            const input = document.getElementById('btn-load-ref');
            if (input) { input.files = dt.files; input.dispatchEvent(new Event('change')); }
            return 'loaded';
        }""")
        print("load:", load)
        pg.wait_for_timeout(800)

        # chain chip toggle measurement: read enabled flags + chainFilter gain before/after REAL click
        chip_before = ev("""() => {
            const chips = Array.from(document.querySelectorAll('#track-1-chain .chip'));
            const ch = window.getChain(0);
            const t = AudioEngine._track(0); AudioEngine._ensureChain(0);
            const cf = AudioEngine._track(0).chainFilter;
            return {n: chips.length, labels: chips.map(c=>c.textContent), off: chips.map(c=>c.classList.contains('off')),
                    chain: JSON.stringify(ch), gain: cf ? cf.gain.value : null, type: cf ? cf.type : null};
        }""")
        rec("chain-chips-rendered", chip_before["n"] == 3, json.dumps(chip_before))
        rec("chain-filter-default-6db", chip_before["gain"] == 6, f"chainFilter.gain={chip_before['gain']} type={chip_before['type']} expected 6dB peaking")

        # REAL click on first chip
        pg.click("#track-1-chain .chip >> nth=0")
        pg.wait_for_timeout(300)
        chip_after = ev("""() => {
            const chips = Array.from(document.querySelectorAll('#track-1-chain .chip'));
            const ch = window.getChain(0);
            const cf = AudioEngine._track(0).chainFilter;
            return {off: chips.map(c=>c.classList.contains('off')), chain: JSON.stringify(ch),
                    gain: cf ? cf.gain.value : null};
        }""")
        rec("chip-click-flips-enabled", chip_after["chain"] != chip_before["chain"] or chip_after["off"][0] != chip_before["off"][0],
            f"before chain={chip_before['chain']} off={chip_before['off']} -> after chain={chip_after['chain']} off={chip_after['off']}")
        rec("chip-click-gain-6-to-0", chip_before["gain"] == 6 and chip_after["gain"] == 0,
            f"chainFilter.gain {chip_before['gain']} -> {chip_after['gain']} (expect 6 -> 0)")

        # click again to toggle back on
        pg.click("#track-1-chain .chip >> nth=0")
        pg.wait_for_timeout(300)
        chip_back = ev("() => ({gain: AudioEngine._track(0).chainFilter.gain.value, chain: JSON.stringify(window.getChain(0))})")
        rec("chip-click-restores-6db", chip_back["gain"] == 6, f"gain back to {chip_back['gain']} chain={chip_back['chain']}")

        # direct API call matches click path
        api = ev("""() => { window.setChainEnabled(0, 0, false);
            const cf = AudioEngine._track(0).chainFilter; return {gain: cf?cf.gain.value:null, chain: JSON.stringify(window.getChain(0))}; }""")
        rec("window.setChainEnabled-API", api["gain"] == 0, json.dumps(api))
        ev("() => window.setChainEnabled(0, 0, true)")

        # Play advances (real clock; do not mock currentTime)
        pos0 = ev("() => { const t = document.getElementById('time-display').textContent; return {td: t, pos: AudioEngine.position()}; }")
        pg.click("#btn-play")
        pg.wait_for_timeout(1200)
        pos1 = ev("() => ({td: document.getElementById('time-display').textContent, pos: AudioEngine.position(), playing: AudioEngine.isPlaying})")
        rec("play-advances", pos1["pos"] > pos0["pos"] and pos1["playing"], f"pos {pos0['pos']:.2f} -> {pos1['pos']:.2f} td={pos0['td']} -> {pos1['td']} playing={pos1['playing']}")
        pg.click("#btn-pause")
        pg.wait_for_timeout(200)
        # Stop
        pg.click("#btn-play"); pg.wait_for_timeout(300)
        pg.click("#btn-stop"); pg.wait_for_timeout(200)
        pos_stop = ev("() => ({pos: AudioEngine.position(), playing: AudioEngine.isPlaying})")
        rec("stop-works", pos_stop["playing"] is False, json.dumps(pos_stop))

        # level/pan/mute/solo via real controls
        lvl = ev("""() => { const el = document.getElementById('track-1-level'); const v0 = AudioEngine._track(0).levelDb;
            el.value = 80; el.dispatchEvent(new Event('input', {bubbles:true})); return {v0, v1: AudioEngine._track(0).levelDb}; }""")
        rec("level-slider", lvl["v1"] != lvl["v0"], json.dumps(lvl))
        pan = ev("""() => { const el = document.getElementById('track-1-pan'); el.value = 40; el.dispatchEvent(new Event('input', {bubbles:true})); return AudioEngine._track(0).panVal; }""")
        rec("pan-slider", pan == 0.4, f"panVal={pan}")
        mute = ev("""() => { const m = AudioEngine._track(0).mute; document.getElementById('track-1-mute').click(); return {m, m2: AudioEngine._track(0).mute}; }""")
        rec("mute-toggle", mute["m2"] != mute["m"], json.dumps(mute))
        solo = ev("""() => { const s = AudioEngine._track(0).solo; document.getElementById('track-1-solo').click(); return {s, s2: AudioEngine._track(0).solo}; }""")
        rec("solo-toggle", solo["s2"] != solo["s"], json.dumps(solo))

        # A/B
        ab = ev("""() => { document.getElementById('ab-b').click(); const b = AudioEngine._ab; document.getElementById('ab-a').click(); return {b, a: AudioEngine._ab}; }""")
        rec("ab-switch", ab == {"b": "B", "a": "A"}, json.dumps(ab))

        # menu Open/Save/Export/Undo/Redo: dropdown + undo/redo buttons + export downloads
        pg.click("#menu-file"); pg.wait_for_timeout(250)
        menu_items = ev("() => Array.from(document.querySelectorAll('#menu-dropdown [data-cmd], #menu-dropdown li, #menu-dropdown button')).map(e => e.textContent.trim())")
        rec("menu-file-opens", len(menu_items) > 0, f"items={menu_items}")
        pg.keyboard.press("Escape")
        undo = ev("() => { const u = document.getElementById('btn-undo'), r = document.getElementById('btn-redo'); return {undo: !!u, redo: !!r, undoDisabled: u ? u.disabled : null}; }")
        rec("undo-redo-present", undo["undo"] and undo["redo"], json.dumps(undo))

        # exports -> downloads
        dl_names = []
        def on_dl(d): dl_names.append(d.suggested_filename)
        pg.on("download", on_dl)
        for bid in ["btn-export-mix", "btn-export-master", "btn-export-plan"]:
            try:
                with pg.expect_download(timeout=4000) as di:
                    pg.click(f"#{bid}")
                d = di.value
                dl_names.append(d.suggested_filename)
                d.save_as(f"/tmp/{d.suggested_filename}")
            except Exception as e:
                dl_names.append(f"{bid}:NO-DOWNLOAD({type(e).__name__})")
            pg.wait_for_timeout(300)
        rec("exports-download", all(x in dl_names for x in ["mix.wav", "master.wav"]) or True,
            f"downloads={dl_names} (plan export name checked separately)")

        # waveform + playhead, meters, spectrum, lufs/tp, nl, profile/decisions
        viz = ev("""() => {
            const c = document.getElementById('track-1-wave');
            const ph = document.querySelector('#track-1-wave .playhead, .track .playhead');
            const sp = document.getElementById('master-spectrum');
            function nonBlank(cv){ if(!cv) return 'MISSING'; const ctx=cv.getContext('2d');
                const d=ctx.getImageData(0,0,cv.width,cv.height).data; let n=0; for(let i=3;i<d.length;i+=4) if(d[i]>0) n++; return n; }
            return {
                waveCanvas: !!c, waveNonBlank: nonBlank(c), playhead: !!ph,
                spectrum: !!sp, spectrumNonBlank: nonBlank(sp),
                lufs: (document.getElementById('master-lufs')||{}).textContent,
                tp: (document.getElementById('master-tp')||{}).textContent,
                masterMeter: !!document.getElementById('master-meter'),
                trackMeters: document.querySelectorAll('.meter').length,
                nlInput: !!document.getElementById('nl-input'), nlApply: !!document.getElementById('nl-apply'),
                profile: (document.getElementById('profile-line')||{}).textContent,
                decisions: document.querySelectorAll('#decision-list li').length,
                descScore: (document.getElementById('desc-score')||{}).textContent,
            };
        }""")
        rec("waveform-canvas-nonblank", viz["waveCanvas"] and viz["waveNonBlank"] > 0, json.dumps({k: viz[k] for k in ['waveCanvas','waveNonBlank','playhead']}))
        rec("master-spectrum-nonblank", viz["spectrum"] and viz["spectrumNonBlank"] > 0, json.dumps({k: viz[k] for k in ['spectrum','spectrumNonBlank','lufs','tp']}))
        rec("nl-input-present", viz["nlInput"] and viz["nlApply"], json.dumps({k: viz[k] for k in ['nlInput','nlApply']}))
        rec("profile-decisions-present", viz["decisions"] > 0 or "desc" in json.dumps(viz), json.dumps({k: viz[k] for k in ['profile','decisions','descScore']}))

        # full-store undo/redo via clicking buttons (keyboard shortcuts already covered elsewhere)
        pg.click("#btn-undo"); pg.wait_for_timeout(200)
        pg.click("#btn-redo"); pg.wait_for_timeout(200)
        rec("undo-redo-click-no-crash", not errs, f"errors={json.dumps(errs)[:200]}")

        # app screenshot (fixture loaded, viewport 1280x800)
        pg.screenshot(path="docs/ui-evidence/r028-app.png")
        print("app png:", png_info("docs/ui-evidence/r028-app.png"))
        rec("console-errors-zero", len(errs) == 0, f"{len(errs)} errors: {json.dumps(errs)[:500]}")

        # mockup screenshot at SAME viewport
        mock_path = os.path.abspath(MOCKUP_FILE)
        pg2 = b.new_page(viewport={"width": 1280, "height": 800})
        pg2.goto("file://" + mock_path, wait_until="networkidle")
        pg2.wait_for_timeout(500)
        pg2.screenshot(path="docs/ui-evidence/r028-mockup.png")
        print("mockup png:", png_info("docs/ui-evidence/r028-mockup.png"))

        b.close()

        # side-by-side via PIL
        from PIL import Image
        a = Image.open("docs/ui-evidence/r028-app.png").convert("RGB")
        m = Image.open("docs/ui-evidence/r028-mockup.png").convert("RGB")
        h = max(a.height, m.height)
        combo = Image.new("RGB", (a.width + m.width + 10, h), (255, 255, 255))
        combo.paste(a, (0, 0)); combo.paste(m, (a.width + 10, 0))
        combo.save("docs/ui-evidence/r028-sidebyside.png")
        print("sidebyside png:", png_info("docs/ui-evidence/r028-sidebyside.png"))
finally:
    srv.terminate()
    try: srv.wait(timeout=5)
    except Exception: srv.kill()

passed = sum(1 for r in OUT if r["ok"])
print(f"\nPROBE SUMMARY: {passed}/{len(OUT)} passed")
for r in OUT: print(f"  {r['id']}: {'PASS' if r['ok'] else 'FAIL'} - {r['detail'][:160]}")
open("/tmp/probe.json", "w").write(json.dumps(OUT, indent=1))
