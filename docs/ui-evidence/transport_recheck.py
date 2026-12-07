"""R-042 supplementary recheck (headless Chromium). Diagnoses check3 (A/B) and checks
Play clock + playhead motion. Serve /work on 127.0.0.1:8781 first.
Uses two 6 s sine buffers (A=440 Hz, B=660 Hz, same peak 0.5) loaded via
AudioEngine.setTrackBuffer / setTrackBufferB before Play."""
import json, math, os
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8781/mixer/ui/index.html"
OUT = "docs/ui-evidence/transport-recheck.txt"

LOAD = """
() => {
  const ctx = AudioEngine.ensureCtx();
  const sr = ctx.sampleRate, n = sr * 6;
  const mk = f => { const b = ctx.createBuffer(1, n, sr), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = 0.5 * Math.sin(2 * Math.PI * f * i / sr); return b; };
  AudioEngine.setTrackBuffer(0, mk(440));
  AudioEngine.setTrackBufferB(0, mk(660));
  return {state: ctx.state, sr};
}
"""
RMS = """
(k) => { const a = k === 'master' ? AudioEngine.analyser : AudioEngine.tracks[k].analyser;
  if (!a) return 0; const b = new Float32Array(a.fftSize); a.getFloatTimeDomainData(b);
  let s = 0; for (const v of b) s += v * v; return Math.sqrt(s / b.length); }
"""
def db(x): return -200.0 if not x or x <= 0 else 20 * math.log10(x)

def avg(page, n=5, gap=120):
    v = []
    for _ in range(n):
        page.wait_for_timeout(gap); v.append(page.evaluate(RMS, "master"))
    return sum(v) / len(v)

def main():
    lines, errs = [], []
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        page = br.new_page(viewport={"width": 900, "height": 600})
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(BASE); page.wait_for_timeout(600)
        info = page.evaluate(LOAD)
        lines.append(f"loaded buffers: {json.dumps(info)}")
        page.click("#btn-play"); page.wait_for_timeout(300)
        t0 = page.evaluate("() => AudioEngine.ctx.currentTime")
        ph0 = page.evaluate("() => { const e=document.querySelector('.playhead'); return e ? e.getBoundingClientRect().left : null; }")
        page.wait_for_timeout(1000)
        t1 = page.evaluate("() => AudioEngine.ctx.currentTime")
        ph1 = page.evaluate("() => { const e=document.querySelector('.playhead'); return e ? e.getBoundingClientRect().left : null; }")
        clock_ok = t1 - t0 > 0.8
        lines.append(f"PLAY clock: ctx.currentTime {t0:.3f} -> {t1:.3f} (delta {t1-t0:.3f} s over ~1 s) {'PASS' if clock_ok else 'FAIL'}")
        lines.append(f"PLAYHEAD left px: {ph0} -> {ph1} {'PASS' if (ph0 is not None and ph1 is not None and ph1 != ph0) else 'FAIL'}")
        page.click("#ab-a"); a = avg(page)
        page.click("#ab-b"); b = avg(page)
        diff = db(a) - db(b)
        ab_ok = abs(diff) <= 0.5 and b > 0
        lines.append(f"A/B: A_rms_db={db(a):.2f} B_rms_db={db(b):.2f} diff={diff:.2f} dB (LU proxy, RMS) {'PASS' if ab_ok else 'FAIL'}")
        page.click("#ab-a"); page.wait_for_timeout(150)
        page.click("#btn-stop") if page.query_selector("#btn-stop") else None
        br.close()
    lines.append(f"console_errors: {len(errs)} {json.dumps(errs)}")
    os.makedirs("docs/ui-evidence", exist_ok=True)
    open(OUT, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
