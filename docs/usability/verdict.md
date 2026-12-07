# R-046 usability walkthrough verdict — multitrack AI mixer UI (1280×800 headless)

Setup: `python3 -m http.server` in mixer/ui/, Playwright Chromium headless 1280×800, `--mute-audio`. Fixture `mixer/ui/data/tone.wav` (3 s). No mixer/ui/ code touched. Walked as first-time user (Logic Pro basics, never seen this tool). Raw log: /tmp/walk/log.json (not committed).

## Per step (screenshot per step)

1. **First open — step-01.png.** I see: title, File/Edit/View/Help menus, session line "session: none / untitled session · 1 track", transport Play/Pause/Stop, Undo/Redo, A/B buttons, 3 track rows (level/pan/mute/solo, waveform+meter), Master panel w/ LUFS/TP, Descriptors panel, NL input ("e.g. make the vocal louder") + Load reference, export buttons at bottom. Confusion: no hint what to do first; "session: none" vs "untitled session" unexplained; empty-looking track rows with no audio loaded and no "load audio" affordance.
2. **Load fixture — step-02.png.** File menu: Open… Ctrl+O, Save, Export Master/Mix WAV, Export Plan, Undo, Redo, Waveform, Help. Open… opens picker (`#btn-upload-json`) but choosing tone.wav did nothing observable: meta still "untitled session · 1 track", session-name still "session: none". **Problem: no UI path to load audio/stems.** Recorded as finding.
3. **Play — step-03.png.** Play pressed, time advanced 0:00→0:01, but btn-play still read "Play" and track-1 meter width stayed 0 %. No audible/visual playback evidence (headless can't hear; meter/play-state are the observable proxies and both flat). Presumably because no audio buffer ever loaded (step 2). Dead end inherits step 2.
4. **Level+pan — step-04.png.** Setting track-1 level=30, pan=40 via slider events left session.tracks unchanged (`levelDb:0,pan:0`) and undoStack length 0. A follow-up real mouse-drag on the slider also moved the slider value (9) without changing session or undoStack. **Problem: track sliders don't write session state via the evident path; change invisible in saved JSON afterward except NL change (step 6 showed levelDb:3).** Workaround note: programmatic `dispatchEvent` didn't register either.
5. **Undo/Redo — step-05.png.** Clicking Undo then Redo: level stayed 30 (the value set in step 4 on the DOM slider). With undoStack empty, undo/redo are no-ops. No crash. **Cannot verify undo/redo actually restore anything**, because no change ever entered the stack in steps 4.
6. **NL prompt — step-06.png.** Typed "make the vocal louder", clicked Apply → status "Applied: louder on track-1". This worked and is the one change visibly reflected in saved JSON (levelDb 3). Best moment of the walkthrough: placeholder example matches what I typed.
7. **A/B toggle — step-07.png.** Clicked B then A; no error, no visible state change captured in text log. Saved JSON shows master.ab "A". Low confidence: visually indistinguishable in time-constrained check.
8. **Export mix+master — step-08.png.** Both downloads succeeded: mix.wav 176,444 B, master.wav 176,444 B. (Identical sizes — consistent with no loaded audio/trivial content; not independently audited.) Worked.
9. **Save → reload → reopen — step-09.png.** Save downloaded 213 B JSON (`untitled session`, track-1 levelDb 3 from step 6, ab A). After reload: back to "untitled session · 1 track", session-name "session: none" — expected untitled state. Reopening saved.json via Open… again produced no observable change (meta/session-name unchanged). **Problem: Open… gives no feedback and session restore not verifiable via UI.** Session JSON itself is sane.

## Problems found

1. **No way to load audio/stems (reproduced).** Open… + tone.wav → nothing loads; no visible "load audio" control; Play then has nothing to play (meter 0%, play button state unchanged). Steps: open UI → File → Open… → select data/tone.wav → observe meta/session-name unchanged, meters flat on Play. This blocks steps 3–5 from meaning anything.
2. **Track level/pan sliders don't update session state (reproduced).** Both synthetic events and a real mouse drag changed the slider's DOM value but `window.__session.tracks` stayed levelDb 0/pan 0 and undoStack stayed length 0. Saved JSON confirmed only the NL-driven change.
3. **Undo/Redo unverifiable (proof gap, consequence of #2).** Buttons clickable, no error, but stack empty so nothing to undo. Absent as a crash; present as a dead end for a stranger testing it.
4. **Open… gives no feedback (reproduced).** No toast/status change on open (session or audio) in steps 2 and 9. Related: "session: none" vs "untitled session" terminology unexplained.
5. **A/B feedback weak (weak evidence).** Toggle accepted, saved JSON shows ab state, but no clearly visible UI difference noted. Marked as not fully verified.
Absent: console/page errors throughout (log: none), NL prompt works, Export downloads work, Save produces valid JSON.

## Verdict

Would a stranger complete the flow? **No — they get stuck at step 2/3.** The single most likely losing step is **loading a session/stems (step 2)**: there's no evident "load audio" path, Open… silently does nothing with the only fixture in the repo, and Play then visibly does nothing (flat meters), so a first-time user has no reason to continue. The product itself may have a loader wired some other way (unverified), but as presented to a stranger it is a dead end. NL prompt, Export, and Save are the bright spots.

## Problems with severity

The problems below are findings from the walkthrough above (step-01.png … step-09.png and `captures/`), recorded as observed. They are not claimed as fixed: a separate UI fix and rerun are in flight, and `rerun.md` will update this verdict with the rerun results.

- **P1 BLOCKING — no UI path to load audio/stems (Open… + tone.wav silent no-op, meta unchanged; evidence step-02/03.png + captures).**
- **P2 BLOCKING — track level/pan sliders do not write session state or undo stack (undo unverifiable).**
- **P3 MAJOR — undo/redo not demonstrated in walkthrough.**
- **P4 MINOR — Open gives no feedback + terminology mismatch.**
- **P5 MINOR — A/B toggle evidence weak.**

Solo a track was never demonstrated in the walkthrough, so solo is UNVERIFIED (not passing).
