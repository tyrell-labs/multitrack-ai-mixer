import json, sys
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:8765/index.html"
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for w, h, name in [(1280, 720, "1280"), (1440, 900, "1440")]:
        pg = b.new_page(viewport={"width": w, "height": h})
        errs = []
        pg.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e, errs=errs: errs.append("pageerror: " + str(e)))
        pg.goto(URL, wait_until="load"); pg.wait_for_timeout(2000)
        pg.screenshot(path=f"docs/ui-evidence/browser-smoke-{name}.png")
        out[name] = {"console_errors": errs, "session_present": pg.evaluate("window.__session != null"),
                     "title": pg.title()}
        if name == "1280":
            sess_before = pg.evaluate("typeof window.__session")
            out["session_type"] = sess_before
            btns = pg.evaluate("Array.from(document.querySelectorAll('button')).map(b=>b.id+'|'+b.textContent.trim())")
            out["buttons"] = btns
            # find Play control
            play = pg.locator("button", has_text="Play").first
            clk_before = pg.evaluate("window.__session && window.__session.audio ? (window.__session.audio.ctx ? window.__session.audio.ctx.currentTime : null) : 'n/a'")
            try:
                play.click(timeout=3000); out["play_click"] = "ok"
            except Exception as e:
                out["play_click"] = "ERR " + str(e).splitlines()[0]
            pg.wait_for_timeout(1500)
            out["play_state"] = pg.evaluate("""(()=>{const s=window.__session; if(!s) return null;
              const a=s.audio||s.engine||null; return {keys:Object.keys(s).slice(0,30),
              isPlaying: a? a.isPlaying : null, ctxTime: a&&a.ctx? a.ctx.currentTime : null,
              position: (a&&a.position)? a.position(): null}})()""")
            out["clock_before"] = clk_before
            pg.screenshot(path="docs/ui-evidence/browser-smoke-play.png")
            out["1280"]["console_errors_after_play"] = list(errs)
        pg.close()
    b.close()
print(json.dumps(out, indent=1, default=str))
