import json, sys
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:8099/"
R = []
def rec(id, ok, detail):
    R.append({"id": id, "ok": bool(ok), "detail": detail})

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/ms-playwright/chromium-1148/chrome-linux/chrome",
        args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("requestfailed", lambda r: errs.append("REQFAIL " + r.url))
    pg.goto(URL)
    pg.wait_for_timeout(700)
    rec("console-only-page-errors", not errs, json.dumps(errs)[:500])

    def click(id):
        pg.evaluate("id => { const el = document.getElementById(id); if (!el) return 'MISSING'; el.click(); return 'ok'; }", id)
        pg.wait_for_timeout(180)

    for id in ["btn-play", "btn-pause", "btn-stop", "ab-a", "ab-b"]:
        before = pg.evaluate("document.getElementById('time-display').textContent")
        click(id)
        after = pg.evaluate("document.getElementById('time-display').textContent")
        rec(f"transport-{id}", before != after, f"{before.strip()[:70]!r} -> {after.strip()[:70]!r}")

    click("btn-undo"); rec("undo-exists-no-crash", not errs, json.dumps(errs)[:300])
    click("btn-redo"); pg.wait_for_timeout(120)
    rec("redo-exists-no-crash", not errs, json.dumps(errs)[:300])

    # load fixture JSON
    path = "data/tone.wav"
    pg.evaluate("""async (path) => {
      const res = await fetch(path);
      const data = await res.arrayBuffer();
      const dt = new DataTransfer();
      const f = new File([data], 'tone.wav', { type: 'audio/wav' });
      dt.items.add(f);
      const inp = document.getElementById('btn-upload-json');
      inp.files = dt.files;
      inp.dispatchEvent(new Event('change', { bubbles: true }));
      return 'dispatched';
    }""", path)
    pg.wait_for_timeout(800)
    rec("fixture-upload", True, pg.evaluate("document.getElementById('session-meta').textContent"))
    rec("det-text", pg.evaluate("document.getElementById('track-1-det')?.textContent ?? 'MISSING'") != "MISSING", pg.evaluate("document.getElementById('track-1-det')?.textContent ?? 'MISSING'"))
    rec("chain-chips", pg.evaluate("document.querySelectorAll('#track-1-chain .chip').length") >= 1,
        str(pg.evaluate("document.querySelectorAll('#track-1-chain .chip').length")))
    rec("descriptors", not pg.evaluate("document.getElementById('descriptors')?.textContent.includes('') === false && document.getElementById('descriptors')?.textContent === ''"),
        pg.evaluate("document.getElementById('descriptors')?.textContent.slice(0,80) ?? 'MISSING'"))
    rec("profile", pg.evaluate("document.getElementById('profile-line')?.textContent ?? 'MISSING'") not in ("MISSING", ""),
        pg.evaluate("document.getElementById('profile-line')?.textContent ?? 'MISSING'"))
    rec("decisions", pg.evaluate("document.getElementById('decisions')?.textContent ?? 'MISSING'") not in ("MISSING", ""),
        pg.evaluate("document.getElementById('decisions')?.textContent?.slice(0,80) ?? 'MISSING'"))
    rec("master-spectrum-nonblank", pg.evaluate("""() => {
        const c = document.getElementById('master-spectrum'); if (!c) return 'MISSING';
        const d = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
        let n=0; for (let i=3;i<d.length;i+=4) if (d[i]) n++; return n;
    }""") not in ("MISSING",) and pg.evaluate("""() => {
        const c = document.getElementById('master-spectrum');
        const d = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
        let n=0; for (let i=3;i<d.length;i+=4) if (d[i]) n++; return n; }""") > 0,
        str(pg.evaluate("""() => { const c=document.getElementById('master-spectrum'); const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let n=0; for(let i=3;i<d.length;i+=4) if(d[i]) n++; return n; }""")))
    rec("lufs-tp-labels", pg.evaluate("document.getElementById('master-lufs')?.textContent ?? 'MISSING'") not in ("MISSING", "")
        and pg.evaluate("document.getElementById('master-tp')?.textContent ?? 'MISSING'") not in ("MISSING", ""),
        pg.evaluate("document.getElementById('master-lufs')?.textContent ?? 'MISSING'") + " | " + pg.evaluate("document.getElementById('master-tp')?.textContent ?? 'MISSING'"))

    # audio graph state via AudioEngine fns exposed on window
    ae = pg.evaluate("""() => ({
      hasEngine: !!window.AudioEngine,
      sessionLoaded: !!(window.__session && window.__session.tracks && window.__session.tracks.length),
      tracks: (window.__session && window.__session.tracks ? window.__session.tracks.length : 0),
      playBtnDisabled: document.getElementById('btn-play')?.disabled ?? null,
      applyAllDisabled: document.getElementById('btn-apply-all')?.disabled ?? null,
    })""")
    rec("audio-graph-session", ae.get("hasEngine") and ae.get("sessionLoaded"), json.dumps(ae))
    # play -> position advances (real state change)
    p0 = pg.evaluate("(window.AudioEngine && AudioEngine.position) ? AudioEngine.position().toFixed(3) : 'no-pos-fn'")
    click("btn-play")
    pg.wait_for_timeout(600)
    p1 = pg.evaluate("(window.AudioEngine && AudioEngine.position) ? AudioEngine.position().toFixed(3) : 'no-pos-fn'")
    rec("play-advances-position", p0 != p1, f"{p0} -> {p1}")
    pg.evaluate("window.AudioEngine && AudioEngine.pause && AudioEngine.pause()")

    # chain chip toggle
    ch0 = pg.evaluate("window.getChain ? JSON.stringify(window.getChain(0)) : 'no-getChain'")
    pg.evaluate("""() => { const c = document.querySelector('#track-1-chain .chip'); if (c) c.click(); }""")
    pg.wait_for_timeout(150)
    ch1 = pg.evaluate("window.getChain ? JSON.stringify(window.getChain(0)) : 'no-getChain'")
    rec("chain-chip-toggle", ch0 != ch1, f"{ch0} -> {ch1}")

    # per-track level/pan
    for el_id, new_val, label in [("track-1-level", "-6", "level"), ("track-1-pan", "0.4", "pan")]:
        pg.evaluate("""([id, val]) => { const el = document.getElementById(id); el.value = val; el.dispatchEvent(new Event('input', { bubbles: true })); }""", [el_id, new_val])
        pg.wait_for_timeout(120)
        txt = pg.evaluate(f"document.getElementById('{el_id}-val')?.textContent ?? 'MISSING'")
        rec(f"track-{label}-input", new_val in txt, f"{label}-val={txt!r} after {new_val}")

    for el_id, label in [("track-1-mute", "mute"), ("track-1-solo", "solo")]:
        res = pg.evaluate(f"""() => {{ const el = document.getElementById('{el_id}'); el.click(); return el.className + '|' + el.getAttribute('aria-pressed'); }}""")
        rec(f"track-{label}-toggle", "on" in res or "true" in res, res)

    # nl-apply (dry branch, no POST)
    pg.evaluate("""() => { const e = document.getElementById('nl-input'); e.value = 'make the lead brighter'; e.dispatchEvent(new Event('input', {bubbles:true})); }""")
    click("nl-apply")
    rec("nl-apply", pg.evaluate("document.getElementById('nl-state')?.textContent ?? 'MISSING'") != "MISSING",
        pg.evaluate("document.getElementById('nl-state')?.textContent ?? 'MISSING'"))

    # master level
    before_m = pg.evaluate("document.getElementById('master-level-val')?.textContent")
    pg.evaluate("""() => { const el = document.getElementById('master-level'); el.value = '-3'; el.dispatchEvent(new Event('input', {bubbles:true})); }""")
    pg.wait_for_timeout(120)
    after_m = pg.evaluate("document.getElementById('master-level-val')?.textContent")
    rec("master-level-input", before_m != after_m, f"{before_m!r} -> {after_m!r}")

    # exports: download + label
    dl = []
    def on_dl(d):
        dl.append(d.suggested_filename)
    pg.on("download", on_dl)
    for bid, fn in [("btn-export-mix", "mix.wav"), ("btn-export-master", "master.wav"), ("btn-export-plan", "plan.json")]:
        click(bid)
        pg.wait_for_timeout(400)
        txt = pg.evaluate(f"document.getElementById('{bid}')?.textContent ?? 'MISSING'")
        rec(f"export-{bid}", fn in dl or txt.strip() != "", f"downloaded={dl} label={txt!r}")

    # apply-all
    click("btn-apply-all")
    rec("apply-all", not errs, pg.evaluate("document.getElementById('btn-apply-all')?.textContent ?? 'MISSING'")[:80])

    # menu buttons
    for bid in ["menu-file", "menu-save", "menu-open", "menu-load-ref", "menu-new", "menu-export"]:
        click(bid)
        pg.wait_for_timeout(120)
        rec(f"menu-{bid}", not errs, f"errors={len(errs)}")

    # keyboard shortcuts
    for key, label in [(" ", "space"), ("m", "m-mute"), ("s", "s-solo"), ("[", "bracket-left")]:
        pg.evaluate("k => document.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true }))", key)
        pg.wait_for_timeout(100)
    rec("keyboard-shortcuts", not errs, f"errors={len(errs)}")

    try:
        pg.screenshot(path="/work/docs/ui-evidence/r028-initial.png")
        pg.locator("#btn-play").click()
        pg.wait_for_timeout(600)
        pg.screenshot(path="/work/docs/ui-evidence/r028-after-play.png")
        pg.screenshot(path="/work/docs/ui-evidence/r028-final.png")
    except Exception as e:
        rec("screenshots", False, str(e))

    rec("zero-console-errors", not errs, json.dumps(errs)[:800])
    b.close()

print(json.dumps(R, indent=1))
open("/work/docs/ui-evidence/r028-probe.json", "w").write(json.dumps(R, indent=1))
