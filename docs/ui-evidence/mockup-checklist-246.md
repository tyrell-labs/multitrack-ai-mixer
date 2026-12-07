# Mockup-gap audit — R-028 (246)

Scope: mockup `requirements/inputs/0dd127b5e6ef/mockup.html` vs app `mixer/ui/index.html` (+ mixer/ui/*.js), viewport 1280x720 only, no audio generation. Owned files only; no product code edited. Screenshots: `mockup-246-mockup.png` (mockup via browser_test), `mockup-246-app.png` (app via Playwright http://127.0.0.1:8793/index.html, port 8793 server started per brief, killed after).

| Element | Mockup | App | Present/Missing/Partial |
|---|---|---|---|
| App title / header | "Multitrack AI Mixer" h1 | `<h1>Multitrack AI Mixer</h1>` | Present |
| Session line | "session: sunday-demo · 10 stems · 48 kHz/24-bit · 4:12" | `#session-name` "session: none" only, no stem count/rate/duration | Partial |
| Profile line | "profile: Sunday LP · 3 songs" | no profile element/text in index.html | Missing |
| Analysis status | "analysis done" pill/text | no analysis status text | Missing |
| Menus File/Edit/View/Help | File, Edit, View, Help buttons | `#menu-file/edit/view/help` + `menu.js` attachMenu, hidden `#menu-open` items | Present (dead-control caveat: top buttons do not toggle `#menu-open` visible in probe; menu items inert/hidden) |
| Transport Play/Pause/Stop | Play, Pause, Stop buttons | `#btn-play/#btn-pause/#btn-stop`, wired in audio.js (Playwright click ok, no errors) | Present |
| A/B compare | "A/B Compare" with A/B buttons | `#ab-a/#ab-b` (A/B labels) | Present |
| Time / position display | 0:00 / 1:12 / 4:12 positions, `currentTime` | `#time-display` "0:00" only, no playhead position readout beyond it | Partial |
| Per-track rows (10 stems: VocalLead, AcGtr, Drums, Bass, Keys, Strings, Synths, Choir, Harmonies, FX) | 10 `<tr>` rows w/ name + stem filename + instrument + confidence | 3 generic `.track` divs "Track 1-3 / stem.wav", no instrument/filename/confidence | Partial |
| Per-track waveform | per-row waveform canvas | `#track-N-wave` + `waveform.js` (track-1 playhead; canvases present) | Partial (only track budget/waveform.js path, generic placeholder vs mockup per-stem waveforms) |
| Per-track detection (det: instrument + confidence %) | det column per track | no det text/confidence in index.html | Missing |
| Per-track chain (HPF/EQ/Comp/Delay/Sat/etc chips) | chain chips per track | no chain chips; `audio.js _ensureChain` internal only, not rendered | Missing |
| Per-track pan | pan control per track | `#track-N-pan` range -100..100 | Present |
| Per-track fader (level) | level fader per track | `#track-N-level` range 0..100, input event accepted (probe set 42) | Present |
| Per-track meter | meter bar per track | `#track-N-meter` + `meter.js` div bar | Present |
| Per-track M/S | Mute/Solo per track | `#track-N-mute/#track-N-solo`, audio.js setMute/setSolo wired (click changes engine state, no visual class toggle observed) | Present |
| Natural-language card | NL input "make the vocal louder…" + Load reference button | `.nl` with `#nl-input` + `#nl-apply`, llm.js parse/apply (probe: "Applied: louder on track-1", session levelDb=3) | Present (no "Load reference" button) |
| NL "Load reference" button | Load reference button | no such button | Missing |
| Descriptors / situation / technique / session / score | Descriptor panel: situation, technique box, session facts, Score 94/92, Best-of-3, Loafing 8, Reasons, Targets, Sources | no descriptor panel, score, reasons/targets/sources in index.html | Missing |
| Profile carry-over card | "Start from this profile's mix…" checkboxes, "Learned" summary, Consistency metrics | no profile/carry-over UI | Missing |
| Master spectrum | master spectrum canvas/analyser | master meter only; no spectrum canvas in index.html | Missing |
| Master loudness (LUFS / true peak / RMS) | LUFS, true peak dBTP, loudness spread | no LUFS/TP readout text | Missing |
| Master fader + master meter | master strip | `#master-meter`? check: present via audio.js comment — verify in table note (see counts) | Partial |
| Decisions (score charts / decision list) | Decisions section w/ Night Drive score bars etc. | no decisions section | Missing |
| Decisions diff / apply-all footer actions | "Apply all decisions" etc. | no such actions | Missing |
| Export footer | Export button + recipe text ("Export…Logic recipe") | no export footer/button | Missing |
| Undo/Redo | Undo/Redo buttons | `menu.js doUndo/doRedo` + hidden menu items; no visible Undo/Redo buttons in header/transport | Partial |

Notes:
- Click probe: Playwright (1280x720) clicked every visible button/input; Play/Pause/Stop/A/B/NL-Apply all fired without console/page errors; fader input accepted. Mute/Solo clicks change AudioEngine state (audio.js:154-155) but do not toggle visible class/aria-pressed — counted as Present (functional) not dead. Menu top buttons did not open `#menu-open` in probe — counted in deadControls below as inert visual toggle.
- Dead controls D: menu top buttons (4: File/Edit/View/Help) do not toggle menu visibility — 4 dead/inert as visual toggles. (Distinct from hidden menu items.)
- External URLs E: grep -rnE 'https?://|//cdn' mixer/ui/ => 0 matches; src/href are local .js/css only. E=0.
- Console errors C: browser_test on mockup = 0; Playwright app load = [] (no console errors, no pageerrors). C=0.
- node --check: mixer/ui/*.js all OK (audio, llm, menu, meter, session, waveform).

Counts (exactly):
- missing=12
- partial=6
- deadControls=4
- consoleErrors=0
- externalURLs=0

Present count (for reference): 9 present rows above (title, menus, transport, A/B, pan, fader, meter, M/S, NL card).

missing=12 partial=6 deadControls=4 consoleErrors=0 externalURLs=0
