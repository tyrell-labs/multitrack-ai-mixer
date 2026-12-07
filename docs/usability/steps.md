# R-046 usability walkthrough — steps and artifacts

Source: prior walkthrough (commit 062d768), 1280x800 headless Chromium, `--mute-audio`,
fixture `mixer/ui/data/tone.wav` (3 s). No `mixer/ui/` code touched. This file is
bookkeeping only — it indexes existing artifacts; it does not re-run anything.
Raw log `/tmp/walk/log.json` was not committed (per verdict.md).
CLI captures in `captures/` come from `walkthrough.sh` (see its header: CLI-only,
no browser UI / no Web Audio) and `render_captures.py` (renders `.txt`/static
report to PNG screenshots only).

## UI walkthrough steps (step-01.png … step-09.png)

| step | action | screenshot file | result |
|---|---|---|---|
| 01 | First open of the UI | step-01.png | Layout visible (menus, session line, transport, Undo/Redo, A/B, 3 track rows, Master LUFS/TP, Descriptors, NL input, export). Confusion noted: no "what to do first" hint; no load-audio affordance; empty track rows. |
| 02 | File → Open… with tone.wav | step-02.png | **Failure (P1):** picker is `#btn-upload-json`; choosing tone.wav was a silent no-op — meta still "untitled session · 1 track", session name still "session: none". No UI path to load audio/stems. |
| 03 | Press Play | step-03.png | Time 0:00→0:01, but btn-play still read "Play" and track-1 meter stayed 0%. No audible/visual playback evidence. |
| 04 | Track level/pan sliders | step-04.png | **Failure (P2):** sliders moved visually but did not write session state / undo stack (per verdict.md). |
| 05 | Undo/redo | step-05.png | **Unverifiable (P3):** no observable state change to confirm undo/redo works (per verdict.md). |
| 06 | A/B compare | step-06.png | **Weak feedback (P5):** button state changed but no clear audible/visual A/B difference was observable headless (per verdict.md). |
| 07 | NL input / Load reference, Descriptors area | step-07.png | Panels present; no audio loaded so no meaningful NL/reference effect could be demonstrated. |
| 08 | Export buttons (Master/Mix WAV, Plan) | step-08.png | Buttons present at bottom; export of a loaded mix could not be demonstrated because no audio was ever loaded (P1). |
| 09 | Final state / re-check session line | step-09.png | Session still "none"/"untitled" (P4 terminology unexplained); no load feedback at any point. |

## CLI captures (captures/*.png + captures/*.txt, from walkthrough.sh)

Each `.txt` is rendered to the same-basename `.png` by `render_captures.py`.

| step | action | screenshot file | result |
|---|---|---|---|
| 00 | Create temp workdir (`mktemp -d`) | captures/00_workdir.png / captures/00_workdir.txt | OK: `workdir: /tmp/ux_walk.EUR7` (path only). |
| 01 | `mixer synth --seed 1 --out session --sr 22050 --duration 2` | captures/01_synth.png / captures/01_synth.txt | OK: 2.0 s, 6 instruments (drums/bass/keys/pad/guitar-lead/bvox), key F, 22050 Hz. |
| 01b | Fixture check: `ls stems`, wave header of drums.wav | captures/01b_fixture.png / captures/01b_fixture.txt | OK [exit 0]: stems present; drums.wav 22050 Hz, 2.0 s. |
| 02 | `mixer run --stems stems --out out --sr 22050` | captures/02_run.png / captures/02_run.txt | OK [exit 0]: mix.wav + master.wav + mix-plan.json/.md written (sha256 recorded in txt). |
| 03 | `mixer report --plan out/mix-plan.json --out report.html` | captures/03_report.png / captures/03_report.txt | OK [exit 0]: report.html written (8249 bytes). |
| 04 | Static checks on report.html (grep scripts/http/headings) | captures/04_html_grep.png / captures/04_html_grep.txt | OK [exit 0]: 1 `<script`, 0 `http`, headings Master/Tracks/Warnings, contains `drums.wav`. |
| 04 | Rendered static report view | captures/04_static.png (PNG only, no .txt) | Static rendering of report.html for visual inspection. |
| 05a | `mixer set --track drums --gain-db -3` (first attempt, no plan path) | captures/05a_set.png / captures/05a_set.txt | **Failure [exit 1]:** `error: plan file not found: mix-plan.json (pass --plan FILE or run mixer run …)`. Documented CLI friction, not a UI result. |
| 05b | Re-run with edited plan (`mixer run --plan edited.json` → out2) + report2 | captures/05b_edit_rerun.png / captures/05b_edit_rerun.txt | OK: out2/mix.wav + master.wav written with different sha256 than out/ (edit took effect at CLI level). |
| 05c | RMS comparison out/mix.wav vs out2/mix.wav | captures/05c_effect.png / captures/05c_effect.txt | OK [exit 0]: RMS dBFS before -25.89, after -26.15 (small −0.26 dB change; effect measurable but modest). |
| 06 | Top-level gain edit (drums gain_db=-6.0 in plan JSON) → re-run to out4 | captures/06_toplevel_gain_negative.png / captures/06_toplevel_gain_negative.txt | Mixed/negative signal: sha256 of out4/mix.wav differs from out/mix.wav (673a… → 4de1…), so CLI honours the edit — contrasting with the UI sliders, which do not (P2). |

## Not demonstrated

- **Solo a track:** never demonstrated in UI steps or CLI captures. Unverified, not passing.
- **Waveform presence (partial):** track waveform canvases exist in step-01.png etc., but no audio was ever loaded (P1), so no real waveform content was demonstrated.
- **Playhead movement:** not demonstrated as a moving playhead; only transport time 0:00→0:01 in step-03.png with Play button still reading "Play".
- **Meter movement:** not demonstrated; track-1 meter stayed at 0% in step-03.png.

Honest note: where logs show failures (step-02 Open… no-op, step-04 sliders,
05a_set exit 1), this table says so. No step was re-run for this file.
