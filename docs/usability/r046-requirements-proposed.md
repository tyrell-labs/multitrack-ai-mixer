# R-046 — proposed requirements (proposal only, NOT an edit to REQUIREMENTS.md)

Derived from the R-046 walkthrough verdict (`verdict.md`) and artifacts indexed in
`steps.md`. Only the BLOCKING problems (P1, P2) are covered here. Severity for all
five problems is in `verdict.md` ("Problems with severity"). These proposals must
be reviewed/approved before anyone edits `REQUIREMENTS.md`.

## P1 (BLOCKING) — no UI path to load audio/stems

Symptom: a first-time user cannot get any audio into the UI. File → Open… opens a
picker bound to `#btn-upload-json`; choosing `mixer/ui/data/tone.wav` is a silent
no-op — the session line stays "session: none" / "untitled session · 1 track" and
no track waveform/meter content ever appears. Without loaded audio the whole
mixer (play, meters, NL, export) is unusable, so this blocks everything downstream.

Evidence: `step-02.png` (Open… chosen, no state change), `step-03.png` (Play:
time advances but meter 0%, button still "Play"), `step-04.png` (sliders act on
empty tracks); CLI side shows the audio itself is fine — `captures/01_synth.txt`
/ `captures/01b_fixture.txt` (synth stems, valid WAV), `captures/02_run.txt`
(`mixer run` produces mix/master). So the gap is purely the UI load path.

Suggested fix direction: wire a visible file input (accepting audio/stems, e.g.
`<input type=file accept="audio/*,.wav">`) to `decodeAudioData` and then to the
existing `setTrackBuffer` path, add each decoded file as a named track, and show
a status toast ("Loaded tone.wav — 3.0 s, 1 track") plus the session name update.
Open… should either reuse this input or be relabelled to what it actually opens
(JSON plan), so audio loading is discoverable.

Re-test plan: re-run the 1280×800 headless walkthrough: (1) open UI, choose
tone.wav via the new visible control, assert session/track name updates and a
toast appears; (2) assert waveform canvas is non-blank and Play moves the meter
off 0%; (3) load ≥2 stems and assert each appears as its own track. Record
new step screenshots; P1 passes only if all three hold.

## P2 (BLOCKING) — track level/pan sliders don't write session state/undo stack

Symptom: dragging a track level/pan slider moves the thumb but does not write
session state and does not push the undo stack — the change is cosmetic only and
cannot be undone, saved, or exported. A mixer whose faders do nothing is not a
mixer, even once audio loads.

Evidence: `step-04.png` (slider moved, no session/undo effect per verdict.md),
`step-05.png` (undo/redo step could verify nothing — see P3), `step-02.png` /
`step-03.png` (no audio loaded, so sliders had no audible content either).
Contrast at CLI level: `captures/05b_edit_rerun.txt` + `captures/05c_effect.txt`
(a plan gain edit changes mix.wav sha256 and RMS −25.89 → −26.15 dBFS), and
`captures/06_toplevel_gain_negative.txt` (top-level gain edit changes output) —
the engine honours gain edits; only the UI slider path is disconnected.

Suggested fix direction: wire each slider's `input` handler to update the
session state for that track (level/pan), push an undo entry onto the undo stack
(coalesced per drag), and reflect the value in the track's readout/meter path so
the change is visible and persisted through save/export.

Re-test plan: with audio loaded (after P1 fix): (1) move a level slider,
assert session state + readout change and Undo is enabled; (2) Undo, assert the
previous value is restored and Redo re-applies it; (3) export/save and assert
the edited value is present in the exported plan. Record step screenshots;
P2 passes only if undo/redo round-trip holds (which also clears P3's
unverifiability for slider edits).
