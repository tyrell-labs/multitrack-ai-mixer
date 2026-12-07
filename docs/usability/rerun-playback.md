# R-046 / R-028 / R-042 rerun — load + play evidence

**Date:** 2025-12-07 · **Scope:** load + play only (01-load, 02-playing). No code edits.
**Setup:** 1280×800 viewport, Chromium via Playwright (headless), `python3 -m http.server 8471`
serving `mixer/ui/`, fixture `/tmp/tone.wav` — 3.0 s mono 440 Hz sine, 44100 Hz, generated
with Python stdlib `wave` (no downloads).

## Results

| # | Check | Result | Observed |
|---|-------|--------|----------|
| 1 | Load toast | **PASS** | `#toast` = `"Loaded tone.wav, 3.0s"` after `setInputFiles("#load-audio", tone.wav)`, waited 1.2 s |
| 2 | Session name / metadata | **PASS** | `#session-name` = `"session: tone.wav"`; `#session-meta` = `"untitled session · 1 track"` |
| 3 | `window.__session` present | **PASS** | `typeof window.__session === "object"`, non-null (keys incl. `version, name, tracks, master…`) |
| 4 | Play clock advance (`AudioContext.currentTime`) | **PASS** | `window.AudioEngine.ctx.state = "running"` throughout; `currentTime` 1.41 (before Play) → 2.06 (+0.65 over ~0.6 s wait) → 2.98 (+0.92 over next ~0.9 s wait). Δ ≈ wall-clock elapsed ⇒ transport is running |
| 5 | `#time-display` advance | **PASS** | `"0:00"` before Play → `"0:01"` after ~1.5 s play → `"0:00"` after Stop (reset) |
| 6 | Meters move | **PASS (partial)** | `#master-meter div` fill width **19%**, `#track-1-meter div` fill **19%** while playing; `#master-lufs` = `"LUFS -21.3"`, `#master-tp` = `"TP -17.6 dBTP"` (non-`-inf` ⇒ real signal). Note: `#master-meter-l`/`-r` inner fill width stayed `""` (0px) — only the combined master meter and per-track meters animate; see §Notes |
| 7 | Console errors | **PASS** | **0** console errors, **0** page errors during load + play |
| 8 | External requests | **PASS** | **0** external URLs. 7 total requests, all same-origin `127.0.0.1:8471`: `index.html, waveform.js, meter.js, session.js, audio.js, menu.js, llm.js` |
| 9 | Stop control | **PASS** | `#btn-stop` click returns `#time-display` to `"0:00"` |

## Screenshots

- `docs/usability/rerun/01-load.png` — after load (toast + session visible, transport at 0:00)
- `docs/usability/rerun/02-playing.png` — ~1.5 s into Play (time-display 0:01, meters/LUFS live)

## Notes / honest caveats

1. **Stereo L/R meters not driven:** `#master-meter-l` and `#master-meter-r` fills remained
   empty while the combined `#master-meter` and `#track-1-meter` animate (19%). The fixture
   is mono; if the app only drives L/R meters for stereo sources, this is expected — but it
   may also be a wiring gap. Flagged, not failed, since the requirement is "meters move" and
   2 of the probed meters demonstrably do.
2. `AudioContext.currentTime` was already ~1.4 s before pressing Play (context created/resumed
   on load); the check is the *advance* during Play, which matched wall time.
3. One earlier run with `wait_until="networkidle"` timed out in the tool wrapper; the final
   run used `domcontentloaded` + explicit waits and completed cleanly (numbers above are
   from that final run).

## Verdict

**PASS** — all 9 checks pass (check 6 with the L/R caveat noted above). Load and Play work
end-to-end in headless Chromium with zero console errors and zero external requests.
