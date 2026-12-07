"""R-042 transport check (TRANSPORT-TEST). Python Playwright, headless Chromium.
Serve /work with: python3 -m http.server 8781 --bind 127.0.0.1 (run from /work).
Measures from the Web Audio graph (AnalyserNode RMS, dBFS), not from button state.
Signals: synthetic 8 s sine buffers injected via AudioEngine.setTrackBuffer (no
page code loads audio). Engine track 0 = page Track 1 (DOM controls); engine
tracks 1 and 2 have no DOM row, so they are injected for the solo test only."""
import json, math, os, sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8781"
OUT_TXT = "docs/ui-evidence/transport-check.txt"
OUT_PNG = "docs/ui-evidence/transport-check.png"
RESULTS = {}

INJECT = """
async () => {
  const ctx = AudioEngine.ensureCtx();
  if (ctx.state !== 'running') { try { await ctx.resume(); } catch (e) {} }
  const sr = ctx.sampleRate, secs = 8, freqs = [440, 660, 880];
  freqs.forEach((f, i) => {
    const b = ctx.createBuffer(1, sr * secs, sr), d = b.getChannelData(0);
    for (let n = 0; n < d.length; n++) d[n] = 0.5 * Math.sin(2 * Math.PI * f * n / sr);
    AudioEngine.setTrackBuffer(i, b);
  });
  return {state: ctx.state, sampleRate: sr};
}
"""

RMS_JS = """
(k) => {
  const t = k === 'master' ? null : AudioEngine.tracks[k];
  const a = k === 'master' ? AudioEngine.analyser : (t && t.analyser);
  if (!a) return null;
  const buf = new Float32Array(a.fftSize); a.getFloatTimeDomainData(buf);
  let s = 0; for (const v of buf) s += v * v;
  return Math.sqrt(s / buf.length);
}
"""

def db(x):
    return -200.0 if not x or x <= 0 else 20 * math.log10(x)

def sample(page, key, n=3, gap_ms=120):
    """Average RMS over n reads spaced gap_ms apart (steady tone, so this is stable)."""
    vals = []
    for _ in range(n):
        page.wait_for_timeout(gap_ms)
        vals.append(page.evaluate(RMS_JS, key) or 0.0)
    return sum(vals) / len(vals)

def set_slider(page, sel, value):
    page.evaluate("([s,v]) => { const e=document.querySelector(s); e.value=v; e.dispatchEvent(new Event('input',{bubbles:true})); }", [sel, value])

def main():
    os.makedirs("docs/ui-evidence", exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        page = br.new_page(viewport={"width": 900, "height": 600})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "/mixer/ui/index.html", wait_until="load")
        page.wait_for_timeout(300)
        RESULTS["inject"] = page.evaluate(INJECT)
        page.click("#btn-play")
        page.wait_for_timeout(400)
        RESULTS["playing"] = page.evaluate("AudioEngine.isPlaying")

        # (1) Solo on track 1: other tracks' analyser output must be near silent.
        base = {k: sample(page, k) for k in (0, 1, 2)}
        page.click("#track-1-solo")
        page.wait_for_timeout(200)
        solo_btn = page.evaluate("AudioEngine.tracks[0].solo")
        solo = {k: sample(page, k) for k in (0, 1, 2)}
        gains = page.evaluate("() => Object.fromEntries(Object.keys(AudioEngine.tracks).map(k => [k, AudioEngine.tracks[k].gain ? AudioEngine.tracks[k].gain.gain.value : null]))")
        other_db = max(db(solo[1]), db(solo[2]))
        RESULTS["check1"] = {
            "pass": bool(solo_btn and solo[0] > 0.1 and other_db <= -60),
            "baseline_rms_db": {"t1": round(db(base[0]),2), "t2": round(db(base[1]),2), "t3": round(db(base[2]),2)},
            "solo_rms_db": {"t1": round(db(solo[0]),2), "t2": round(db(solo[1]),2), "t3": round(db(solo[2]),2)},
            "rule": "other tracks <= -60 dBFS while solo on track 1 (playing), solo track > -20 dBFS",
            "solo_button_state": solo_btn,
            "gain_nodes_after_solo": gains,
        }
        page.click("#track-1-solo")  # unsolo
        page.wait_for_timeout(200)

        # (2) Live level change while playing. Slider 80 -> 70 = -4 dB -> -6 dB (request -2.0 dB).
        #     Then 70 -> 85 = -6 dB -> -3 dB (request +3.0 dB). Measured on track 1 analyser.
        r = []
        for frm, to in [(80, 70), (70, 85)]:
            set_slider(page, "#track-1-level", frm); page.wait_for_timeout(250)
            before = sample(page, 0, n=4)
            set_slider(page, "#track-1-level", to); page.wait_for_timeout(250)
            after = sample(page, 0, n=4)
            req = (to - frm) / 5.0
            meas = db(after) - db(before)
            r.append({"slider": f"{frm}->{to}", "requested_db": round(req,3),
                      "measured_db": round(meas,3), "error_db": round(meas-req,3)})
        RESULTS["check2"] = {"pass": all(abs(x["error_db"]) <= 0.1 for x in r), "steps": r,
                             "rule": "|measured - requested| <= 0.1 dB"}

        # (3) A/B toggle: two versions must have loudness within 0.5 LU.
        #     Only one version is loaded (no B buffer exists in the page), so measure A and B as-is.
        set_slider(page, "#track-1-level", 80); page.wait_for_timeout(200)
        page.click("#ab-a"); page.wait_for_timeout(200)
        a_rms = sample(page, "master", n=4)
        page.click("#ab-b"); page.wait_for_timeout(200)
        b_rms = sample(page, "master", n=4)
        diff = db(a_rms) - db(b_rms)
        RESULTS["check3"] = {"pass": abs(diff) <= 0.5 and b_rms > 0,
                             "A_rms_db": round(db(a_rms),2), "B_rms_db": round(db(b_rms),2),
                             "diff_db_approx_LU": round(diff,2),
                             "note": "RMS proxy for loudness (no K-weighting/gating). B gain is hard-coded 0 in audio.js ('stub, no B buffer yet')."}
        page.click("#ab-a"); page.wait_for_timeout(100)

        # (4) Every track has a drawn waveform canvas; playhead moves over it.
        wave = page.evaluate("""() => {
          const tracks = [...document.querySelectorAll('.track')];
          const info = tracks.map(t => {
            const w = t.querySelector('.wave');
            const c = w && w.querySelector('canvas');
            let ink = 0;
            if (c) { const d = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
              for (let i = 3; i < d.length; i += 4) if (d[i] > 0) ink++; }
            return {track: t.dataset.track, wave: !!w, canvas: !!c, inkPixels: ink};
          });
          return {tracks: info.length, perTrack: info,
                  playhead: !!document.querySelector('.playhead, [data-playhead], #playhead'),
                  attachWaveformCalls: typeof window.attachWaveform};
        }""")
        ok_canvas = wave["tracks"] > 0 and all(x["canvas"] and x["inkPixels"] > 0 for x in wave["perTrack"])
        RESULTS["check4"] = {"pass": bool(ok_canvas and wave["playhead"]), "dom": wave,
                             "note": "attachWaveform is never called by index.html, so no canvas is drawn and no playhead element exists"}

        page.screenshot(path=OUT_PNG)
        RESULTS["console_errors"] = errors
        br.close()

    lines = ["R-042 transport check (headless Chromium, 900x600, synthetic 8 s sine tones 440/660/880 Hz)", ""]
    for k in ("check1", "check2", "check3", "check4"):
        c = RESULTS[k]
        lines.append(f"{k}: {'PASS' if c['pass'] else 'FAIL'}")
        lines.append("  " + json.dumps({x: y for x, y in c.items() if x != 'pass'}, indent=None))
    lines.append("console_errors: " + json.dumps(RESULTS["console_errors"]))
    lines.append("full results: " + json.dumps(RESULTS))
    with open(OUT_TXT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0

if __name__ == "__main__":
    sys.exit(main())
