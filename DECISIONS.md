# Decisions

## 2026-12-07 — Wake-up 198
- R-028/R-042/R-043: ELDON forbade repeating the failed browser-UI approach (4 failed build attempts: ui-player-step1 not started, ui-app-build not started). Do NOT attempt another browser/Web-Audio build until a working browser environment is confirmed. Split differently instead: (a) verify the wheel actually installs/runs (R-030/R-044 support), (b) stage the CI-built Mac zip into release/assets (R-044). R-028/R-042/R-043 stay in_progress with the documented limitation in docs/ui-limitation.md. R-030 needs per-OS Actions evidence (user-dispatchable workflow_dispatch exists but queen cannot reach GitHub); R-045 needs human licence sign-off; R-046 needs a stranger test. No release requested.

## 2026-12-07 — Wake-up 200 (user decision)
- User said "Yes, agents sign": human_signoff is REPLACED by a two-agent sign-off for R-045. First agent (licence-first) opens the licence page of the exact file (evidence_url) and records verbatim licence text, URL, date and recomputed SHA-256. Second, different agent (licence-second) re-opens the page, re-computes the checksum, and records `agent_signoff` {agent, date, decision, what_checked}. The two agent identities must differ (gate enforces this).
- Licence policy narrows to CC0, public-domain and CC BY only (CC-BY-3.0/4.0, CC0-1.0, plus an explicit public-domain entry if needed). Any other licence_id must still fail the gate.
- `tools/manifest_gate.py` + its tests + docs are updated so the gate passes only with a valid `agent_signoff` and fails without it. All evidence (verbatim texts, fetched URLs, dates, checksums, both sign-offs) is kept under `docs/real-music/` for user audit. Reversible: revert this entry and the gate change to restore the human-sign-off policy.

## 2026-12-07 — Wake-up 210 (user decision: micro-tasks + ONE billing blocker)
- GitHub Actions is refused: "recent account payments have failed or your spending limit needs to be increased". Billing — only the user can fix (pay / raise limit). Treated as ONE blocker scoped to the macOS-run evidence of R-030/R-044. Standing evidence stays the existing green run 47796727593. No wake-ups spent on Actions until billing clears; all other work continues.
- R-028/R-042/R-043 unbuilt for 8h because full-UI tasks let agents read the whole project and run out of steps writing NOTHING. Retry counters reset by ELDON. New approach (user): MICRO-TASKS on smart tier, parallel_ok. Each task writes exactly ONE file ≤150 lines, names exact functions, restricts reading to named files only, and has a one-line test. Split: (1) mixer/ui/index.html layout+menu from mockup → (2) mixer/ui/style.css → (3) mixer/ui/audio.js (audible() + graph + node test) → (4) mixer/ui/waveform.js → (5) meter.js/spectrum.js → (6) mixer/ui/session.js (state+undo/redo+save/load+node test) → (7) mixer/ui/menu.js → (8) mixer/serve_api.py → ONE integration task → ONE Playwright browser test (Play produces advancing clock, solo mutes others, save/reopen identical, zero console errors).

## 2026-12-07 — Wake-up 211 (billing lifted: repo public, MIT)
- Billing block lifted (repo made public, MIT). New micro-tasks started: ui-micro-html created mixer/ui/index.html (ids verbatim, committed version kept — no style.css split); ci-fix-mac investigated macos-app.yml/package.yml/tools/make_app.py but saved nothing. Next: save the identified CI patches, then continue UI micro-files (audio.js → waveform.js → meter.js → session.js → menu.js → serve_api.py), one integration pass, one browser test.

## 2026-12-07 — Wake-up 212
- mixer/ui/index.html ids kept verbatim (no style.css task). Assigned parallel micro-tasks: ci-patch-save (R-030/R-044) to save the workflow/make_app.py patches, and ui-micro-audio (R-028/R-042) to write mixer/ui/audio.js ≤150 lines with node-checkable audible/solo. Both done: audio.js 133 lines, node --check PASS, audible/solo test PASS; CI patch 3 files +22/-10, py_compile + YAML parse PASS, pushed as 748c1a8. New Actions runs 47892484434 (Package) and 47892484332 (macos-app) queued at check. 31/38 verified, 7 open.

## 2026-12-07 — Wake-up 213
- Progress: mixer/ui/index.html and mixer/ui/audio.js are in. CI patch pushed; runs 47892484434/47892484332 queued. Assigned parallel micro-tasks: ui-micro-wave (mixer/ui/waveform.js, drawWaveform + playhead, fake 4s buffer Node test) and ui-micro-meter (mixer/ui/meter.js, RMS + meter loop, 4-sample fake analyser test), ≤150 lines each, one file each. Then session.js, menu.js, serve_api.py, one integration pass, then one Playwright browser test. No release requested. 31/38 verified, 7 open (R-028, R-030, R-042, R-043, R-044, R-045, R-046).

## 2026-12-07 — R-028 housekeeping (pan phrases)
- Pan phrases are in scope for R-022/R-028: 'pan vocals left' and 'pan drums right' must parse; implemented in mixer/ui/llm.js via token-set match and setTrackPan.
- Browser smoke test is pending.
