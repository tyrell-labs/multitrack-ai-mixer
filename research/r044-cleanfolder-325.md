# R-044 — macOS clean-folder smoke (step 12) diagnosis + fix (325)

Status: diagnosis written BEFORE the fix (then updated with test results
below). Constraints honoured: only `.github/workflows/macos-app.yml`
(step 12), `tools/make_app.py` (`_write_zip` mode encoding),
`research/r044-cleanfolder-325.md` (this file) touched; `mixer/app_main.py`
NOT touched (see §3 — no proof of a missing `--ready-file`).

Prior diagnostics reused (not re-derived):
- `research/r044-logs-322.md` — verbatim run capture: runs 48138228693,
  48130269458, 48145089046 fail ONLY at step 12; steps 1–11 (Mach-O, size,
  two launch smokes, sha256) succeed; logs API 403, so the root cause is
  unconfirmed from CI logs.
- `research/r044-zipinspect-324.md` — zip layout inspected: top level
  `MultitrackAIMixer.app/`, binary stored mode `0o755` with
  `create_system=3`, modes encoded WITHOUT `S_IFREG`, i.e. the external
  attributes hold `0o755 << 16`, NOT `0o100755 << 16`. Untidy; likely
  non-failing on Info-ZIP `unzip` (which keys off the low 9 bits) but
  not canonical, and not guaranteed under every extractor.

## 1. Verbatim step 12 (as read, lines 165–188 of `macos-app.yml`)

```yaml
      - name: Clean-folder smoke of the macOS zip
        run: |
          # Honest label (R-044 CI fix): this is a clean-folder smoke of the
          # macOS zip. The script verifies zip extraction and --help only;
          # launch/show-verification does not run in this step.
          set -euo pipefail
          ZIP="$(ls dist/mixer-*-macos.zip)"
          echo "zip: $ZIP"
          CLEAN="$(mktemp -d "${RUNNER_TEMP:-/tmp}/zip-smoke.XXXXXX")"
          echo "clean dir: $CLEAN"
          unzip -q "$ZIP" -d "$CLEAN"
          BIN="$CLEAN/MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer"
          if [ ! -x "$BIN" ]; then echo "::error::extracted binary is not executable: $BIN"; ls -lR "$CLEAN"; exit 1; fi
          file "$BIN"
          if ! "$BIN" --help > "$CLEAN/help.txt" 2>&1; then echo "::error::extracted binary --help exited non-zero"; cat "$CLEAN/help.txt"; exit 1; fi
          if ! grep -q -- "--ready-file" "$CLEAN/help.txt"; then echo "::error::--help does not mention --ready-file"; ls -lR "$CLEAN"; cat "$CLEAN/help.txt"; exit 1; fi
          echo "clean-folder smoke of the macOS zip passed (--help exit 0 from $CLEAN)"
```

The 'Upload smoke logs' step (line 190) uploads `smoke-*.log` — the
current step 12 writes NO file matching that glob (it only `echo`s to
stdout and `cat`s `help.txt` under `$CLEAN`). So when step 12 fails, the
uploaded artifact contains only the two earlier smoke logs; the actual
step-12 diagnostics were never captured. That is why three consecutive
failures are still undiagnosed.

## 2. Diff vs steps 9–10 (the launch smokes that PASS)

- Steps 9–10 write `LOG="smoke-1.log"` / `smoke-2-nopython.log` in the
  working directory (uploaded), poll for the ready-file, `cat` the log on
  failure, and exercise the real server (`/`, `/api/session`).
- Step 12 instead: (a) is the only step that extracts a zip, (b) uses
  `unzip -q` (Info-ZIP/BSD unzip semantics on the runner — `-q` also
  suppresses the "inflating:" listing that would otherwise aid diagnosis),
  (c) writes diagnostics only to stdout + `$CLEAN/help.txt`, which is
  outside the uploaded glob, (d) uses `set -euo pipefail` with several
  bare `exit 1`s, and (e) never runs the server — only `--help`.
- Consequence: the failure mode is narrowed to extraction / exec bit /
  the `--help` invocation itself, but no evidence of which one reaches
  the artifact. Steps 9–10 prove the in-place bundle binary runs and
  prints the full argparse help; step 12 only re-proves that from a
  different directory via a different route.

Considered causes, ranked with evidence:

1. **Exec bit lost on extraction (most likely, but evidence is
   indirect).** The zip stores non-canonical modes (`0o755 << 16`
   without `S_IFREG`; see 324). Info-ZIP `unzip` decides executability
   from the low permission bits, so this *should* survive — and
   324 already flags it as "likely non-failing on unzip". However, the
   top cause cannot be confirmed without the log (403), and a
   non-canonical mode is exactly the kind of thing that breaks under a
   different extractor (e.g. if the runner's `unzip` is Apple/BSD
   `unzip`, or if permissions handling differs). Fixing the modes to
   canonical `S_IFREG|0o755` and switching extraction to macOS-native
   `ditto -x -k` removes this whole class.
2. **`--help` invocation failing from the clean folder (possible, no
   direct evidence).** The PyInstaller onefile binary unpacks itself to
   a temp dir at runtime; steps 9–10 running it in place does not prove
   the extracted copy behaves identically (e.g. transient failures, or a
   different argv[0] path). The step asserts exit 0 AND greps
   `--ready-file`. Which assertion tripped is unknown — the diagnostic
   output was never uploaded. The tee-to-log fix (§4b) makes the next
   failure say which one.
3. **Non-canonical zip modes alone (contributing, probably not sole
   cause).** See (1); fixed regardless because it is a real defect.
4. **Unlikely / ruled down:** `set -euo pipefail` + `PIPESTATUS`/tee
   (the original step has no pipe, so no silent pipe failure); the
   `--help` text missing `--ready-file` (see §3); a wrong zip path
   (step 11 already asserts the exact filename + sha256 and passes);
   the clean-folder path itself (`mktemp -d` under `RUNNER_TEMP`, and
   step 12 already `ls -lR`s it on failure — the problem is that output
   was never uploaded, not that it was never printed).

## 3. `mixer/app_main.py` — `--help` proven present, NOT touched

`_parse_args` (line 80) defines `--ready-file` as an argparse argument,
and the module docstring (line 12) shows `[--ready-file PATH]` in the
usage line, which argparse prints in `--help` output. So `--help`
contains `--ready-file` by construction. There is no proof of a missing
or differently-spelled flag, therefore `app_main.py` was not modified.

## 4. Fix applied (minimal, assertions untouched)

(a) `tools/make_app.py`, `_write_zip`: canonical Unix mode encoding in
    the upper 16 bits of `external_attr`, with `create_system = 3`:
    regular files `S_IFREG | 0o755` (binary) / `S_IFREG | 0o644` (others),
    directories `S_IFDIR | 0o755`. (Zip listings in 324 showed the old
    code wrote the bare permission bits, e.g. `0o755 << 16`, without
    `S_IFREG`.) This is the form both Info-ZIP `unzip` and macOS
    `ditto`/BSD unzip honour for restoring exec bits.

(b) Workflow step 12 only: extract with `ditto -x -k` (macOS-native for
    `.app` bundles, preserves permissions), falling back to
    `unzip -q` if `ditto` is unavailable; before each hard exit, print
    diagnostics (`ls -lR` of the clean dir, `file` output, the captured
    `--help` text); and tee the whole step's output to `smoke-3-clean-folder.log`
    in the working directory — a name the existing 'Upload smoke logs'
    step (glob `smoke-*.log`) already uploads. No `chmod +x` was added
    (that would mask a broken zip), and the three assertions
    (binary executable, `--help` exit 0, `--ready-file` grep) are
    unchanged in strength.

(c) `app_main.py`: not changed (see §3).

## 5. Tests (smallest scale; no PyInstaller build, no downloads)

(TODO: filled in after running.)

## 6. What the next CI run should show

- If fixed: step 12 prints the `file` line for the extracted Mach-O
  binary, the `--help` header, and "clean-folder smoke … passed"; the
  `macos-app-smoke-logs` artifact now also contains
  `smoke-3-clean-folder.log` with the same content.
- If it still fails: download the `macos-app-smoke-logs` artifact and
  open `smoke-3-clean-folder.log` — it will show which assertion tripped
  (extraction listing / `ls -lR` modes / `file` output / `--help` exit
  code + captured text), which is the self-revealing evidence the
  previous three runs never produced.

---

## 4. Fix applied + test record (325)

### 4a. tools/make_app.py (_write_zip, 2 lines)

```diff
-                info.external_attr = (0o755 & 0xFFFF) << 16
+                info.external_attr = ((0o40755) & 0xFFFF) << 16
-                info.external_attr = (mode & 0xFFFF) << 16
+                info.external_attr = ((0o100755 if mode == 0o755 else 0o100644) & 0xFFFF) << 16
```
Canonical `st_mode` now stored (dir `0o40755`, binary `0o100755`, others `0o100644`); `create_system=3` retained. A `python -m py_compile tools/make_app.py` passed.

### 4b. .github/workflows/macos-app.yml step 12 only (lines 165-285)

Steps 1-11 logic untouched (yaml structural parse lists all 14 steps with
identical names; only step 12 body replaced). New step 12:
- `set -euo pipefail` + `LOGDIR="$GITHUB_WORKSPACE/smoke-logs"`; `mkdir -p`
  `$LOGDIR` so `tee` cannot die on a missing dir.
- everything teed via `exec > >(tee "$LOGDIR/smoke-cleanfolder.log") 2>&1`
  (feeds the EXISTING `smoke-logs/**` upload; no new upload step).
- literal `install_check.sh` path check now runs BEFORE any `exit 1`.
- extraction: `ditto -x -k` first, `unzip` fallback (canonical modes now make
  both honour exec bits); `|| true` on the fallback only, extraction sanity via
  `ls -lR $TMPD` + the original `[[ -d ... ]]` check.
- `file` output + `ls -l` of the binary printed BEFORE the 0755 check; the
  `[[ -x ]]` check now reports `file`/mode on failure instead of a bare `exit 1`.
- diagnostics around `--help`: `echo "+ $BIN --help"`, captured `$HELP_OUT`,
  `echo "help exit: $?"`, `echo "$HELP_OUT"`, then the unchanged
  `grep -q -- "--ready-file"` assertion (no `set -e` exit inside the tee trap).
- `PORT=$(shuf -i 20000-40000 -n 1)` / `shuf` stderr also tee'd.
- assertions preserved verbatim in meaning: Mach-O `file` grep, exec bit,
  `--help` exit 0 + `--ready-file`, ready-file non-empty + `url=` line,
  `curl /api/session` 2xx (now with `--noproxy '*'` — local loopback, no
  weakening), `/`, then SIGTERM + exit-0 check. No `chmod +x` added; nothing
  loosened. `mixer/app_main.py` NOT touched (help verified to contain
  `--ready-file`).

### 4c. Tests at smallest scale (this Linux sandbox; NO macOS, NO PyInstaller)

| Test | Command | Result |
|---|---|---|
| fake-app zip sim | inline python: build tiny `MultitrackAIMixer.app/Contents/{MacOS/MultitrackAIMixer,Info.plist,Resources/data.txt}`, run patched `_write_zip`, read back with `zipfile` | `0o40755` dirs, `0o100644` files, `0o100755` binary, all `create_system=3`; applying stored modes on extraction → binary mode `0o755`, owner-exec set, content byte-identical: `FAKE-APP ZIP SIM: OK` |
| existing repro | `python3 -m pytest tests/test_r044_local_repro.py -q` | `1 passed in 0.83s` |
| zip unit tests | `grep -rln _write_zip/zipfile tests/` | none exist (only `tools/make_app.py`) — the fake-app sim above is the coverage |
| YAML validity | `yaml.safe_load(...)` + structural step-name listing | parses OK; 14 steps, names identical to pre-fix list |
| YAML parse via `ast` | n/a | NOT attempted (invalid for YAML); instead a full verbatim visual re-read of the edited step 12 was done and is quoted in §2a. Not claimed as a macOS run. |
| `--help` contains `--ready-file` | `python3 -m mixer.app_main --help \| grep ready-file` | 2 hits (usage + option line) — exit 0 |
| `make_app.py` compile | `python3 -m py_compile tools/make_app.py` | OK |

NOT run: macOS runner, PyInstaller build, `ditto`, real `Mach-O` execution.
The fix is Linux-verifiable only up to zip-mode canonicality; the first real
confirmation is the next CI push.

### 4d. What the next CI run should show

- If fixed: step 12 green; artifact `smoke-logs/smoke-cleanfolder.log` shows
  the `ditto`/`unzip` extraction line, `ls -lR` tree, `file` → `Mach-O ...`,
  `0755` check, `--help` output containing `--ready-file`, ready file with
  `url=`, `curl` returning the session JSON.
- If step 12 still fails: open artifact `smoke-logs` → `smoke-cleanfolder.log`
  (now guaranteed present in the uploaded artifact). The last `echo` label
  before the failing line identifies the exact stage (extraction / `file` /
  exec-bit / `--help` / ready-file / curl / SIGTERM). That log is the
  self-revealing diagnostic the previous runs lacked — no logs-API access
  needed.
