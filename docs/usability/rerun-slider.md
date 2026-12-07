# Re-verification: slider / A-B / export-toast fixes (commit adf7f5a)

- Date: 2026-12-07 (rerun of 2026-12-07 fixes, commit adf7f5a)
- Test scale: tiny — 3 s mono 440 Hz 44 100 Hz `tone.wav` generated with stdlib `wave` to `/tmp`
- Serve: `mixer/ui` via `python3 -m http.server` on localhost (Whisper.cpp-style stdlib server)
- Browser: headless Chromium (Playwright, 131.0.6778.33) at 1280×800, `##load-audio` / real `input` events / `Ctrl+Z` / real clicks only (no direct `AudioEngine` calls except read-only state probes)

| Check | Result | Measured |
|---|---|---|
| 1. Load `tone.wav` via `#load-audio` → session tracks | **PASS** | toast `Loaded tone.wav, 3.0s`; `session.tracks[0].id == "track-1"`, level 0 dB, pan 0.0 |
| 2. Level slider `#track-1-level` → 100 (−4 dB default → 0 dB, `(v−100)/5`) | **PASS** | `session.tracks[0].levelDb == 0.0` (Δ 0.0 dB ≤ 0.1) |
| 3. Pan slider `#track-1-pan` → 40 (0.40) | **PASS** | `session.tracks[0].pan == 0.40` (Δ 0.00 ≤ 0.05) |
| 4. `Ctrl+Z` × 2 reverts to start | **PASS** | after 1×: pan 0.0, level 0 dB, undo 1 / redo 1; after 2×: level 0 dB, pan 0.0, undo 0 / redo 2 = start state |
| 5. A/B `#ab-b` / `#ab-a` → `session.master.ab` | **PASS** | A→B: `master.ab == "B"` **and** `AudioEngine._ab == "B"`; back to A: both `"A"` |
| 6. Export Mix `#btn-export-mix` → download + toast in `#toast` | **PASS** | download `mix.wav` (176 444 B); toast `"Exported mix.wav"` visible in `#toast` |
| 7. Console errors / page errors / external requests | **PASS** | 0 / 0 / 0 external (non-localhost) requests |

Every "done when" check passed; no failing values to report.

## Residual notes (not defects per the acceptance criteria)

- `session.ab` is `null` until the first A/B switch (only `session.master.ab` is initialised to `"A"` in `session.js` constructor/`loadSession`). The UI actually reads `session.master.ab`, so A/B works, but `session.ab` being `null` while `master.ab == "A"` is a minor inconsistency worth normalising (`mixer/ui/session.js`, `loadSession` — also the undo/`setMasterAB` path doesn't write back `session.ab` initial default).
- Screenshot: `docs/usability/rerun/06-slider.png` (1280×800, after export, toast visible).

## Fixes verified (adf7f5a)

1. Slider handlers dispatch to real track id (`getTrackIdForSlider`, `mixer/ui/menu.js` — `track-1` instead of the former `__rerun_1` ghost id), with `Session.setTrackLevel`/`setTrackPan` also reaching `AudioEngine` (`mixer/ui/audio.js`).
2. A/B toggle writes `session.master.ab` and `AudioEngine.setAB`/`_ab` together in `mixer/ui/menu.js` (shared `syncABUI`).
3. Export success now calls `showToast()` in `mixer/ui/menu.js` (`Exported mix.wav` in `#toast`), unlike the silent export in `rerun-s1-s4.md §4.2`.

## Cleanup for R-041 / R-046

- Remove or retire the stale `docs/usability/rerun-load.md`, `rerun-play*.md`, `rerun-controls.md`, `rerun-ab-export.md` chain and the unused `mixer/ui/` `audio.js` ghost-track comment leftovers if any remain; several of those docs describe behaviour already superseded by this rerun.
