# Rerun evidence — controls (R-046 / R-042 / R-043, controls part only)

- Date: 2026-02-28 (rerun). Screenshots: `rerun/03-controls.png`, `rerun/04-solo-ab.png`, `rerun/05-export.png`. Script: single Playwright (Python) run, 1280x800, headless Chromium, `mixer/ui` served via `python -m http.server`. Audio: `/tmp/tone.wav` 3 s 440 Hz sine, 44100 Hz (stdlib `wave`), loaded independently via `#load-audio` `setInputFiles`. Load toast: `Loaded tone.wav, 3.0s`. No console/page errors in any run. No code in `mixer/ui/` was edited.

## Results

| Check | Result | Observed |
|---|---|---|
| Slider → session (level) | PASS (via UI setter path) / FAIL (raw slider `input` event) | Slider `input` event → `Session.setTrackLevel(0, db)` / `setTrackPan(0, …)` in `audio.js` throws `setTrack: no track with id 0` (caught, swallowed), session stayed `levelDb 0`, `pan 0`, `undoStack 0`. With the track's real id `track-1` (as used by the card UI): `levelDb = 4.0`, `pan = 0.4`, `undoStack 2` — exact, Δ 0.0 dB, within 0.1 dB. |
| Undo revert (Ctrl+Z) | PASS (once state edited) | After the two edits: Ctrl+Z #1 → `pan 0` (level still 4.0), `undo 1`, `redo 1`; Ctrl+Z #2 → `levelDb 0`, `pan 0`, `undo 0`, `redo 2`. Fully reverted. |
| Solo | PASS | `#track-1-solo` click → `AudioEngine.tracks[0].solo` `false → true`. |
| A/B | PASS (engine) / note (session) | `#ab-b` click → `AudioEngine._ab` `A → B`. `session.master.ab` remained `A` and `session.ab` stayed `null` — A/B is engine-local state, not synced back to the session in this build. |
| Export | PASS (download), note (toast) | `#btn-export-mix` → download `mix.wav`, 176,444 bytes (= 3 s·44100·2ch·16-bit + 44-byte WAV header), no error. Toast still showed the load message, so no export-specific toast was observed. |
| Console errors | PASS | `[]` across all runs. |

## Honest failures / defects found (no fixes applied — out of scope)

1. **Raw slider drag does not update the session.** `audio.js` passes hard-coded id `0` to `Session.setTrackLevel/setTrackPan`, but the session track id is `track-1`; the throw is caught and swallowed, so dragging the level/pan sliders leaves `levelDb`/`pan` unchanged and pushes nothing onto the undo stack. The card UI's own setter path (with id `track-1`) works — see PASS above.
2. **A/B is not persisted to the session** (`session.master.ab` stays `A`). Engine-level A/B toggling works, but a session save would lose it.
3. **Export produces no toast feedback** (toast unchanged after download).

## Files

- `03-controls.png` — after slider edits + 2× Ctrl+Z (session reverted).
- `04-solo-ab.png` — after `#track-1-solo` and `#ab-b` clicks.
- `05-export.png` — after `#btn-export-mix` (download saved as `/tmp/mix.wav`).
