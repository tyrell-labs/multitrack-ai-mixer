# R-044 verification evidence — GREEN macOS CI run 48148495099

R-044 (sole open must-have at the time of this doc) is the real macOS app
requirement: a double-clickable, bundled-runtime `MultitrackAIMixer.app`
that needs no system Python, verified on a real macOS runner.

All quotes below are VERBATIM from the CI log files on disk under
`.tyrell/ci/` (copied from the macOS CI run's `smoke-logs/` artifacts).
No app rebuild was performed for this documentation: the artifact below
is the CI-built one.

## CI run identification

- CI run: **48148495099**
- Commit: **4f306f6** (origin/main)
- Status: **completed/success** (per `.tyrell/CI.md` line:
  `48148495099  completed/success  macOS app  4f306f6  2026-12-08T19:59:23Z  https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48148495099`)
- Run URL: https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48148495099
- Step 12 is the **clean-folder `ditto` extraction smoke**: the workflow
  step named `Clean-folder smoke of the macOS zip` in
  `.github/workflows/macos-app.yml` extracts `dist/mixer-0.2.0-macos.zip`
  with `ditto -x -k` into a fresh temp dir and tees diagnostics to
  `smoke-logs/smoke-cleanfolder.log` (the file copied to
  `.tyrell/ci/smoke-cleanfolder.log`). Its step-12 banner is:

```
== step12 clean-folder smoke (diagnostics on) ==
```

## Verbatim log lines — `.tyrell/ci/smoke-cleanfolder.log` (step 12)

Mach-O `file` line (verbatim):

```
/Users/runner/work/_temp/zip-smoke.HsRwiA/MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer: Mach-O 64-bit executable x86_64
```

`--help` exit-0 line (verbatim):

```
help exit code: 0
```

Server-ready OK line (verbatim):

```
clean-folder smoke: zip -> extract -> Mach-O -> --help -> server-ready (port 49182) OK
```

Zip size (verbatim `ls -l` line from the step-12 log):

```
-rw-r--r--   1 runner  staff  15201725 Dec  8 20:00 mixer-0.2.0-macos.zip
```

Binary size (verbatim `ls -l` line from the step-12 log):

```
-rwxr-xr-x   1 runner  staff  15198944 Dec  8 20:00 MultitrackAIMixer
```

Extraction method line (verbatim):

```
extract: ditto -x -k OK
```

Binary permissions line (verbatim):

```
-rwxr-xr-x  1 runner  staff  15198944 Jan  1  1980 /Users/runner/work/_temp/zip-smoke.HsRwiA/MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer
```

Single top-level `MultitrackAIMixer.app/` — verbatim zip listing from
`.tyrell/ci/zip-list.txt`:

```
Archive:  dist/mixer-0.2.0-macos.zip
  Length      Date    Time    Name
---------  ---------- -----   ----
        0  01-01-1980 00:00   MultitrackAIMixer.app/Contents/
     1038  01-01-1980 00:00   MultitrackAIMixer.app/Contents/Info.plist
        0  01-01-1980 00:00   MultitrackAIMixer.app/Contents/MacOS/
 15198944  01-01-1980 00:00   MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer
        0  01-01-1980 00:00   MultitrackAIMixer.app/Contents/Resources/
      755  01-01-1980 00:00   MultitrackAIMixer.app/Contents/Resources/README.txt
---------                     -------
 15200737                     6 files
```

Every entry shares the single top-level prefix `MultitrackAIMixer.app/`
(no second top-level entry exists).

## Verbatim log lines — `.tyrell/ci/smoke-1.log` (launch smoke)

```
READY http://127.0.0.1:49175/ port=49175
Multitrack AI Mixer 0.2.0 listening on http://127.0.0.1:49175/
GET / -> 200
GET /api/session -> 200
{"status":"ok","version":"0.2.0","session":{"name":"untitled session","version":1,"tracks":[]}}exit_code=0
```

## Verbatim log lines — `.tyrell/ci/smoke-2-nopython.log` (no system Python)

```
READY http://127.0.0.1:49178/ port=49178
Multitrack AI Mixer 0.2.0 listening on http://127.0.0.1:49178/
```

This run was executed with `python3` removed from `PATH` (the workflow
step `Launch smoke — no system python3 in PATH` builds a restricted
`PATH` containing only bash/sh/curl/sleep/kill/grep/cat/head/seq/tee
symlinks and asserts `python3` is not resolvable under it), proving the
app does not depend on the system Python interpreter — the bundled
PyInstaller runtime is self-contained.

## Bundle sizes (independent recompute on the CI artifact)

- `mixer-0.2.0-macos.zip`: **15201725 bytes** on disk
  (`.tyrell/ci/mixer-0.2.0-macos.zip`, copied unchanged into
  `release/assets/mixer-0.2.0-macos.zip`).
- `MultitrackAIMixer` (Mach-O binary inside the zip):
  **15198944 bytes** (uncompressed entry size).
- SHA-256 of the zip: `a1072ea94a32f5d8e344d911f0cda67be9c182b536dadc07c04801e0836fc18a`
  (matches the CI sidecar `.tyrell/ci/mixer-0.2.0-macos.zip.sha256`).

## User-only blocker

**There is NO user-only blocker for R-044**: no macOS setting change,
no token, no account, and no manual step is required from the user to
verify this requirement. The only user-visible note is that the app is
unsigned (no paid Apple Developer signing/notarization): on first launch
macOS may require right-click → Open (or an equivalent Gatekeeper
confirmation) for `MultitrackAIMixer.app`. That is a distribution note,
not a verification blocker — the bundled runtime itself is proven by the
green CI smokes quoted above.

## No-rebuild note

This evidence doc and the release kit were assembled from the CI-built
artifact already on disk. `mixer/`, `.github/workflows/`, and
`REQUIREMENTS.md` were not touched, and no PyInstaller rebuild was run.
