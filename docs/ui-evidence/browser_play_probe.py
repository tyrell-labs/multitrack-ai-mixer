import json
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:8765/index.html"
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(1500)
    probe = """(()=>{const e=(typeof AudioEngine!=='undefined')?AudioEngine:null;
      return {engine: !!e, isPlaying: e?e.isPlaying:null, ctx: e&&e.ctx?e.ctx.state:null,
              ctxTime: e&&e.ctx?e.ctx.currentTime:null, pos: e&&e.position?e.position():null,
              sessionNonNull: window.__session!=null, timeDisplay: document.getElementById('time-display').textContent,
              sources: e&&e.sources? e.sources.length : null}})()"""
    res["before_play"] = pg.evaluate(probe)
    pg.click("#btn-play"); pg.wait_for_timeout(400)
    res["play_t1"] = pg.evaluate(probe)
    pg.wait_for_timeout(1500)
    res["play_t2"] = pg.evaluate(probe)
    pg.screenshot(path="docs/ui-evidence/browser-smoke-play.png")
    pg.click("#btn-pause"); pg.wait_for_timeout(300)
    res["after_pause"] = pg.evaluate(probe)
    res["console_errors"] = errs
    b.close()
print(json.dumps(res, indent=1, default=str))
