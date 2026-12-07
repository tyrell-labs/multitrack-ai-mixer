# Phase 5 verification — R-028 and R-030 only

Scope per task: R-028 and R-030 this run. R-031, R-032, R-034 previously
verified — not re-verified except confirming `tests/test_cloud.py` pass count.
No product code edited. Test scale: tiny synth session 5 s @ 22050 Hz.

## R-028 — Static HTML report + interactive local interface, offline: **FAILED**

### Commands and results

```
pytest tests/test_report.py -v          -> 5 passed
pytest tests/test_cloud.py -v           -> 14 passed (prior-verified R-031/032/034 suites, count only)
python3 -m mixer synth --seed 1 --duration 5 --sr 22050 --out /tmp/eval5b/session
                                        -> 6 wavs (incl. drums): bass, bvox, drums, guitar-lead, keys, pad
python3 -m mixer run --stems /tmp/eval5b/session --out /tmp/eval5b/run
                                        -> mix.wav, master.wav, mix-plan.json, mix-plan.md (master -14.03 LUFS)
python3 -m mixer report --plan /tmp/eval5b/run/mix-plan.json --out /tmp/eval5b/report.html
                                        -> report.html written, 13119 bytes
grep -c 'http://\|https://' report.html -> 0 (offline OK; inline <style>/<script> only, single <script>)
```

CLI flags used were the actual ones from `--help` (`synth --out/--seed/--sr/--duration`,
`run --stems/--out`, `report --plan/--out`); no `--session` arg needed.

### Browser evidence (Playwright chromium, file://, plus browser_test tool)

- browser_test tool: title "Multitrack AI Mixer report", 62 fps, **console_errors: []**
- Playwright: page loads with **zero console/page errors**; 6 per-track rows
  (`tr[data-track]`), sections MASTER / TRACKS / WARNINGS present, MASTER and
  per-track Chain/EQ stock-plugin steps present. (`mix-plan.json` master block
  present; no separate `logic_steps` key — Logic recipe modelled as per-track
  Chain/EQ steps + master section.)
- Interaction (dispatched real `input` events on sliders):
  - Level slider `input.level[data-track=bass]` 0.0 -> 6.0: paired `.level-val` updates
    to "6.0 dB" **but paired `.level-num` stays "0.0"** (slider->number sync missing).
  - Pan slider `input.pan[data-track=bass]` 0 -> 0.5: `.pan-val` updates to "R50"
    **but `.pan-num` stays "0.00"** (same missing sync).
  - Number input -> slider: setting `.level-num[drums]` -3.0 updates slider to -3
    and `.level-val` to "-3.0 dB" (this direction works).

### Root cause (mixer/report.py JS)

`sync()` is only called from the *number input* listeners; the slider listeners
set `val` only and never update `num.value` (report.py ~lines 90-110). Spec requires
paired number/value displays to update on slider moves — it does not.

### Verdict

FAILED on the interactive done-when (offline generation, structure, error-free load
all pass). Fix: in slider `input` handlers, also set the paired number input value
(same formatted value as current `val`), then re-test sliders both directions.

## R-030 — Cross-platform builds/releases: **VERIFIED (honest local-only docs)**

Read in full: `docs/phase-1-platforms.md`, `formula/mixer.rb`, `.github/workflows/package.yml`.
Docs honestly state local-only status; no overclaim found.

Quoted gaps:

- docs §5: "**Native CI runs on macOS / Windows runners.** The workflow matrix is
  configured, but it has not been run here (no access to those runners)."
- docs §5: "**Homebrew tap / `brew install`.** The formula still carries
  `PLACEHOLDER-*` url/sha256 until a tagged release wheel exists" — identically,
  formula/mixer.rb header: "TO_BE_STAMPED -- no release URL or sha256 yet ... Do not
  install from this formula as-is."
- docs §5: "No release has been published, no tag created, and nothing uploaded to
  PyPI or GitHub Releases." Workflow header: "no publish / no release / no tag / no
  PyPI or GitHub Release upload"; "Each leg must actually run on its native runner
  to count as evidence; a green Linux leg does not prove macOS/Windows."
- Also honestly recorded: fresh-venv creation FAILED locally (missing ensurepip,
  `--target` fallback used; "No fresh-venv success is claimed"), and Ruby syntax
  check not claimed (ruby unavailable).

Verdict: verified — local-only status is stated accurately and gaps are listed.
