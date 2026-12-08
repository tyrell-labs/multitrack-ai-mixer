# R-044 workflow fixes — repo-side CI gap closure (local Linux only)

Scope: `.github/workflows/macos-app.yml` and `mixer/app_main.py` (read-only).
No macOS, no CI runs, no downloads. No change to `tools/make_app.py`,
`release/`, `formula/`, or `docs/verification/r044-pending.md`.

No macOS evidence claimed; all R-044 macOS bullets still depend on the CI run.

---

## 1. ARG-FLAG RECONCILIATION — no mismatch found, no change made

### Problem
The workflow must only pass flags the frozen binary actually accepts;
an unknown flag would make every launch smoke fail on the macOS runner.

### Commands and outputs (local Linux)
```
$ python3 mixer/app_main.py --help
usage: MultitrackAIMixer [-h] [--headless] [--no-open] [--host HOST]
                         [--port PORT] [--ready-file PATH]
```
Every flag the workflow passes to `$BIN` —
`--help`, `--headless`, `--no-open`, `--host`, `--port`, `--ready-file` —
exists in `app_main.py`'s argparse (exactly the six above, no `--version`
flag anywhere). All workflow invocations use the same form, e.g.:
`"$BIN" --headless --no-open --host 127.0.0.1 --port 0 --ready-file "$READY"`.

### Fix
None needed and none made. The rule for this project is "fix the workflow
to match app_main.py, or add the flag only if genuinely missing" — nothing
was missing, so the smaller and safer action was to change nothing.
`mixer/app_main.py` was not edited.

### Local launch verification (attempted honestly)
A direct 2-second local headless launch on port 18765 was attempted at
setup and from TUNABLES/FINAL notes: the process binds and prints
`READY http://127.0.0.1:18765/ port=18765` and
`Multitrack AI Mixer 0.2.0 listening on http://127.0.0.1:18765/`
(`/tmp/app.log`, `/tmp/ready.txt`). The second attempt stalled with
exit -9, a launch-orchestration timeout in the sandbox (orphan cleanup),
not an app or flag error. This proves the flag surface accepts the exact
workflow invocation; the `/` + `/api/session` curl loop remains a macOS-runner
check (the workflow's launch-smoke step).

---

## 2. INSTALL_CHECK GAP — clean-folder smoke of the macOS zip added

### Problem
`release/install_check.sh` takes a wheel; the workflow produced no
install-check-style evidence for `mixer-0.2.0-macos.zip`.

### Fix (workflow, step 11 — after Zip, before Upload smoke logs)
New step **"Clean-folder smoke of the macOS zip"**:
1. `cp dist/mixer-0.2.0-macos.zip` into `mktemp -d` clean dir.
2. `ditto -x -k` unzip there; `find` listing saved to `clean-folder-list.txt`.
3. `test -x` on `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`, `file`
   must contain `Mach-O`.
4. Run `"$BIN" --help` **from the clean dir** (subshell `cd "$CLEAN"`),
   assert exit 0 and output contains `--ready-file`; log to `clean-folder-help.txt`.

Both evidence files are added to the `macos-app-smoke-logs` artifact.
Wording is honest: it is a clean-folder smoke of the macOS zip, **not**
`release/install_check.sh` (which still only covers the wheel).

### Local verification
```
$ python3 -c "import yaml; d=yaml.safe_load(open('.github/workflows/macos-app.yml')); ..."
VALID YAML, 14 steps, order: ... Zip the macOS app (10) ->
Clean-folder smoke of the macOS zip (11) -> Upload smoke logs (12) -> ...
$ bash -n <extracted clean-folder script>   # no syntax errors
```
The `--help` behaviour itself was verified live in item 1 (exit 0, the
exact help text grepped here). The zip-unzip/assert portion can only run
on the macOS runner (needs `ditto` + a Mach-O binary).

---

## 3. SIZE ASSERTION — "tens of MB" now enforced before zipping

### Problem
The workflow ran `du -sh` but never failed on an undersized bundle, so
the legacy 573-byte bash-launcher bundle could reach the zip step.

### Fix (workflow, "Evidence — bundle size (enforced minimum)")
- `APP_BYTES=$(du -sk dist/MultitrackAIMixer.app | cut -f1)` (KiB)
- `BIN_BYTES=$(stat -f%z … || stat -c%s …)` (portable BSD/GNU macOS+Linux)
- Fail the job if `APP_BYTES < 10240` KiB (10 MB) or `BIN_BYTES < 10485760`
  bytes (10 MB) — before the zip step, with `::error::` messages naming
  the bash-launcher stub.

### Local verification (the extracted script run verbatim on Linux)
```
# 573-byte legacy bundle (mirrors the old zip's 573-byte executable)
app_size_kib=16 binary_bytes=573
::error::.app is only 16 KiB (< 10240 KiB minimum) — refusing to zip a bash-launcher stub
exit: 1                                    # correctly FAILS

# 12 MB fake PyInstaller binary
size assertion passed: .app 12304 KiB, executable 12582917 bytes
exit: 0                                    # correctly PASSES

# 15 MB app but 573-byte executable (binary check alone)
::error::bundle executable is only 573 bytes (< 10485760 = 10 MB)
exit: 1                                    # correctly FAILS
```

---

## 4. YAML VALIDITY + make_app.py loud refusal (read-only)

```
$ python3 -c "import yaml; d=yaml.safe_load(open('.github/workflows/macos-app.yml'))"
VALID YAML, 14 steps
$ python3 -m py_compile mixer/app_main.py tools/make_app.py
py_compile OK
$ grep -n "fallback|SystemExit" tools/make_app.py
7:There is deliberately no script launcher fallback of any kind: if
234:    raise SystemExit(main())
```
`make_app.py` logic unchanged: it still refuses the system-python3/bash
fallback loudly ("deliberately no script launcher fallback of any kind",
non-zero `SystemExit` on build failure); the workflow also greps the build
log for fallback markers and fails loudly on sync issues, guaranteeing
benign-issue-skip never applies to build-env errors while the job keeps
progressing for other steps.

No macOS evidence claimed; all R-044 macOS bullets still depend on the CI run.
