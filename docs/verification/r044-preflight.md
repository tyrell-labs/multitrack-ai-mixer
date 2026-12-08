# R-044 pre-flight — local Linux audit (NOT macOS evidence)

Date: audit run on Linux (this box). Scope: read-only read of
`.github/workflows/macos-app.yml` (201 lines), `tools/make_app.py` (234),
`mixer/app_main.py` (125), `mixer/serve_api.py` (217),
`release/install_check.sh` (17), plus ONE local headless smoke.
R-044 remains UNVERIFIED: no Mac, no Mach-O, no PyInstaller bundle was
built or run here. Nothing below is evidence about macOS.

## 1. Mismatches / risks found (workflow vs code)

No hard flag/path/endpoint break found for the smoke path actually used:

- Flags MATCH: workflow and this smoke invoke
  `--headless --no-open --host 127.0.0.1 --port 0 --ready-file <tmp>`;
  `mixer/app_main.py` argparse accepts all five (`--help` exits 0 and
  lists `--ready-file`). Headless + no-open both gate the browser-open.
- Endpoints MATCH: code routes `/` (static UI) and `/api/session`
  (and `/api/render`); workflow curls exactly `/` and `/api/session`.
- Title MATCH: page title is exactly
  `<title>Multitrack AI Mixer</title>`, the string the workflow greps.
- Version MATCH: `/api/session` returned `"version":"0.2.0"`, matching
  the workflow header claim "wheel builds at version 0.2.0".

Risks / softer mismatches to check on the real Mac run:

1. SIGTERM cleanup NOT proven (see §3): the app was still alive after
   `kill -TERM`; the smoke only ended when the outer `timeout`
   (45 s) killed the wrapper. There is no explicit SIGTERM handler in
   the code read — on macOS the workflow's cleanup step may hang or
   need `kill -9`. Confirm workflow cleanup has a timeout/escalation.
2. Port default drift: `mixer/serve_api.py` has
   `DEFAULT_PORT = 8077` / `HOST = 127.0.0.1`, while the workflow and
   this smoke use ephemeral `--port 0` + ready-file. Safe as long as
   the ready-file path is always used; a run without it would use 8077
   and could collide.
3. `release/install_check.sh` (proves the *installed wheel* from a
   clean folder, `set -euo pipefail`, exit 0 = pass) is a separate
   release check; it was read but NOT executed in this audit, and
   this audit did not confirm the macOS workflow invokes it. Do not
   assume wheel-install coverage from the app workflow alone.
4. `tools/make_app.py` defaults (`--app-name MultitrackAIMixer`,
   `--identifier com.multitrack-ai-mixer.MultitrackAIMixer`,
   PyInstaller `--add-data` for `mixer/ui`, `--distpath/--workpath`
   under `--out`) were read for consistency with the workflow's
   "bash/system-python3 launcher fallback fails loud" claim, but the
   PyInstaller build itself was NOT run on Linux (it would prove
   nothing about Mach-O). Bundle layout on macOS is unproven.

No trivial provably-safe fix was applied: none of the above is a
one-line, provably-safe change on Linux evidence alone (SIGTERM
handling in particular needs a Mac/CI decision). Files changed: only
this document.

## 2. Linux-proven vs macOS-unproven

Linux-PROVEN by this audit:
- `python3 mixer/app_main.py --help` exits 0, flags as above.
- Headless launch on 127.0.0.1 ephemeral port works from the source
  tree (interpreter + `mixer` package + `mixer/ui` present).
- `GET /` -> 200, correct title and real UI body (17,213 bytes).
- `GET /api/session` -> 200, valid JSON session body, version 0.2.0.

macOS-ONLY, UNPROVEN (needs a real macos-latest CI run):
- PyInstaller Mach-O executable and `.app` bundle via `make_app.py`.
- That the frozen binary runs with no system python3 / no source
  tree (workflow's restricted-PATH clean-folder check).
- Zip artefact, codesign/launch on a Mac, GUI/browser open.
- SIGTERM/CI cleanup behaviour on macOS runners.

## 3. Exact smoke results (ONE run, timeout 45 s)

Command (single wrapped command, detached background launch):
`timeout 45 bash -c '... python3 mixer/app_main.py --headless
--no-open --host 127.0.0.1 --port 0 --ready-file $READY &
poll ready-file up to 30 s; curl / and /api/session; kill -TERM'`

Results:
- `--help` exit: 0
- Ready-file port: 39747 (ephemeral, as intended)
- `GET /` -> HTTP 200, `<title>Multitrack AI Mixer</title>`,
  body 17,213 bytes
- `GET /api/session` -> HTTP 200, body:
  `{"status":"ok","version":"0.2.0","session":{"name":"untitled session","version":1,"tracks":[]}}`
- `kill -TERM` + `wait`: process did NOT exit; the 45 s overall
  timeout fired (exit 124). A follow-up `ps` confirmed the app was
  still running and it was then killed with `pkill -f app_main`
  (which also terminated the audit shell, exit -15). Cleanup in
  this smoke therefore FAILED to be graceful — noted in §1.1, not
  hidden.

Conclusion: the app logic/flags/endpoints the macOS workflow depends
on are consistent and work on Linux from source. R-044 still requires
a real macOS CI run (Mach-O bundle, frozen binary without system
python3) before it can be verified.

## 4. Follow-up — SIGTERM-cleanup fix, Linux evidence only (NOT macOS verification)

Date: follow-up run on Linux (this box). Scope: R-044 SIGTERM-cleanup
risk only (§1.1 / §3). This section does NOT verify R-044's macOS /
Mach-O bullets (frozen binary, `.app`, codesign, GUI, CI) — those
still require a real macOS CI run.

### 4.1 Fix

- `mixer/app_main.py`: existing SIGTERM/SIGINT handlers only set an
  event, but `handle_request()` blocks in `accept()`/`select()` with
  no timeout and PEP 475 retries it after a non-raising handler, so
  the loop never saw the event. Added `server.timeout = 0.5` so the
  serve loop wakes every 0.5 s, checks the stop event, closes the
  server and exits 0. Flags, endpoints (`/`, `/api/session`), title
  and version 0.2.0 unchanged.
- `mixer/serve_api.py`: added `install_signal_handlers(server, ...)`
  helper (SIGTERM/SIGINT -> raises `SystemExit`, unblocking the
  accept loop). Not wired into the `app_main.py` headless path, which
  uses the 0.5 s-timeout loop; available for other serve paths.
  Behaviour otherwise identical.
- `.github/workflows/macos-app.yml`: only the two cleanup steps in
  the launch smokes (smoke 1 and smoke 2) changed — graceful
  `kill -TERM`, poll up to 5 s, then `kill -9` escalation with a
  `::warning::` if still alive. Nothing else in the workflow touched.

### 4.2 Smoke results (Linux, ONE run, no 45 s timeout)

Command: detached launch `python3 mixer/app_main.py --headless
--no-open --host 127.0.0.1 --port 0 --ready-file <tmp>`, poll
ready-file, `curl /`, `curl /api/session`, `kill -TERM`, `wait`.

Results:
- Ready-file port: 37895; server banner
  `Multitrack AI Mixer 0.2.0 listening on http://127.0.0.1:37895/`
- `GET /` -> HTTP 200, `<title>Multitrack AI Mixer</title>`
- `GET /api/session` -> HTTP 200,
  `{"status":"ok","version":"0.2.0","session":{"name":"untitled session","version":1,"tracks":[]}}`
- `kill -TERM` + `wait`: process exited on its own, exit code 0,
  in ~0.6 s (well within ~5 s; no 45 s timeout, no SIGKILL needed)

A second confirmation run (python subprocess, `send_signal(SIGTERM)`)
also gave exit 0 in 0.57 s with the same HTTP 200s.

### 4.3 Test subset

`python3 -m pytest tests/ -k "serve or app_main or session" -q`:
**3 passed, 132 deselected in 5.73 s.** (The `tests/test_report.py`
serve-API tests; no test in the subset exercises `app_main.py`'s
signal loop directly, so the §4.2 smoke is the SIGTERM evidence.)

### 4.4 Honest caveats

- Linux evidence only. Does NOT verify R-044's macOS / Mach-O
  bullets, frozen-binary behaviour, or SIGTERM on a Mac runner.
- R-044 is NOT claimed verified by this follow-up.
