# R-044 HEAD check 309 — queued macOS runs: static dry-run

Date: 2026-12-08 (local, no network, no downloads, no GitHub API polling).
Scope: `.github/workflows/macos-app.yml` at HEAD `23a87b1` (2026-12-08 19:10:16 +0100,
"Requirements: R-044 in_progress"), plus the two queued run SHAs cited in
`.tyrell/CI.md` (checked 2026-12-08 19:07:11 +01:00; both still queued there):
`48125686689` on `145aa35` and `48124841869` on `2ee3fbc`. Runners check out the
run's own SHA, not HEAD — so a defect present in a queued SHA is fatal for that
run even if HEAD has since fixed it. That distinction decides the verdict below.
Working tree == HEAD for the workflow file (no uncommitted diff).

## 1. Step-10 fix at HEAD (quoted verbatim)

`git show HEAD:.github/workflows/macos-app.yml` (204 lines), step 10
"Evidence — zip name, sha256 and sidecar", lines 146-159:

```
146:          set -euo pipefail
148:          VER="$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
149:          ZIP="dist/mixer-${VER}-macos.zip"
...
154:          EXPECTED="$(shasum -a 256 "$ZIP" | awk '{print $1}')"
155:          ACTUAL="$(awk '{print $1}' "$ZIP.sha256")"
156:          shasum -a 256 -c "$ZIP.sha256" || { echo "::error::$ZIP.sha256 verification FAILED"; exit 1; }
```

Confirmed: `set -euo pipefail` present on the step-10 block (line 146), and the
VER probe is the single-quoted form `python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])'`
(line 148). No nested double quotes. `tomllib` (stdlib >= 3.11) matches
`actions/setup-python@v5` with `python-version: "3.11"` (step 2).

The queued SHAs differ, and this is the find:

- `145aa35` (2026-12-08 18:03:39 +0000, run `48125686689`): line 148 is
  byte-identical to HEAD's fixed line. Extracting its step-10 block and running
  `bash -n` gives **rc=0**. This queued run has no step-10 syntax hazard.
- `2ee3fbc` (2026-12-08 18:59:29 +0100, run `48124841869`, "Merge parallel agent
  r044-wf-audit-305"): step 10 was `set -o pipefail` plus the old nested-quote line
  `VER="$(python -c "import re; t=open('pyproject.toml').read(); import tomllib; print(tomllib.loads(t)['project']['version']) if hasattr(__import__('tomllib'), 'loads') else '?')"` .
  Extracting that block and running `bash -n` gives **rc=2**:
  `syntax error near unexpected token '('` on `VER="$(python -c "import re; t=open('pyproject.toml').read(); ...`.
  Both `145aa35` and `2ee3fbc` are ancestors of HEAD (`git merge-base --is-ancestor`
  = yes for both), so the fix did reach HEAD — but run `48124841869` checks out
  `2ee3fbc` itself and will abort at step 10 the moment a macOS runner picks it
  up, on a pure repo-side defect. This is the sole failing defect in this check.

## 2. `bash -n` on every `run:` block (PyYAML parse of HEAD workflow)

Parsed `git show HEAD:.github/workflows/macos-app.yml` with PyYAML 6.0.2
(`yaml.safe_load` succeeds; the YAML-1.1 `on:` -> `True` key quirk is cosmetic and
irrelevant to GitHub Actions parsing). 13 steps, 9 `run:` blocks; each block was
written to a temp file and checked with `bash -n`:

| # | step | bash -n rc |
|---|------|-----------|
| 3 | Install PyInstaller, numpy and build | 0 |
| 4 | Build wheel | 0 |
| 5 | Build macOS app with tools/make_app.py | 0 |
| 6 | Evidence — bundle executable is Mach-O | 0 |
| 7 | Evidence — bundle size (enforced minimum) | 0 |
| 8 | Launch smoke — app serves UI and /api/session | 0 |
| 9 | Launch smoke — no system python3 in PATH | 0 |
| 10 | Evidence — zip name, sha256 and sidecar | 0 |
| 11 | Clean-folder smoke of the macOS zip | 0 |

Steps 1-2 (`actions/checkout@v4`, `actions/setup-python@v5`), 12 and 13
(`actions/upload-artifact@v4`) have no `run:` block. No latent syntax hazard in
any block at HEAD. (Same extraction at `145aa35`: all rc=0; at `2ee3fbc`: step 10
rc=2 as quoted above, all other `run:` blocks rc=0.)

## 3. Version / zip-name cross-check

All at HEAD tree, all `0.2.0`:

- `pyproject.toml:7`: `version = "0.2.0"`
- `mixer/__init__.py:14`: `__version__ = "0.2.0"`
- `tools/make_app.py:221`: `zip_name = f"mixer-{version}-macos.zip"` (and
  `tools/make_app.py:238-239`: `sidecar = zip_path.with_suffix(".zip.sha256")` /
  `sidecar.write_text(f"{digest}  {zip_name}\n")` — the sidecar names the same zip)
- Workflow step 10 derives `ZIP="dist/mixer-${VER}-macos.zip"` from tomllib at
  run time (line 149) and checks `<zip>.sha256` (line 155); step 13 uploads
  `dist/mixer-0.2.0-macos.zip` + `dist/mixer-0.2.0-macos.zip.sha256` (lines 202-203).
  Consistent today.

Non-blocking fragility (not a defect at `0.2.0`): steps 4 (`test -f dist/mixer-0.2.0-py3-none-any.whl`, line 52),
5 (`python tools/make_app.py --version 0.2.0`, line 57), 11
(`ZIP="dist/mixer-0.2.0-macos.zip"`, line 167) and 13 hardcode `0.2.0` while step 10
derives it dynamically. A future version bump that updates only `pyproject.toml`
will fail steps 5/11/13 loudly (not silently). Worth a follow-up, not a FAIL.

## 4. Cancellation risk and upload paths

- Job `macos-app`: `runs-on: macos-latest`, no `timeout-minutes` at job or workflow
  level (grep: no matches), no `concurrency:` anywhere in the file — nothing that
  can cancel it. `defaults.run.shell: bash` is set workflow-wide.
- Step 13 "Upload macOS app artifact": `path: | dist/mixer-0.2.0-macos.zip +
  dist/mixer-0.2.0-macos.zip.sha256`, `if-no-files-found: error` — the artifact
  only uploads if both files exist; correct paths, fail-loud policy. Step 12
  "Upload smoke logs" (`if: always()`, `if-no-files-found: warn`) covers
  `smoke-*.log`, `zip-list.txt`, `clean-folder-list.txt`, `clean-folder-help.txt`.

## 5. macOS-only (GNU vs BSD) audit — important check

**The workflow does NOT use `sha256sum` on the macOS job.** Grep over the whole
file: `sha256sum` = 0 matches; `shasum -a 256` = 2 matches (lines 154, 156) plus a
comment noting the portable invocation. `shasum` ships with Perl on both macOS and
Linux runners, so this is the correct cross-platform choice — no GNU-only find here.

Further GNU-only scan over every `run:` block (`sha256sum`, `readlink -f`,
`realpath`, `xargs -r`, `sed -i '`, `grep -P`, `date -d`, `stat -c`): no matches.
What is used is macOS-safe: `ditto -x -k` (line 172, macOS-native unzip),
`file`, `find -maxdepth`, `grep -F -q`, `seq`, `${PIPESTATUS[0]}` (lines 178-179;
`defaults.run.shell: bash` makes this bash, and macOS runs bash 3.2 which supports
`PIPESTATUS`). Intentional non-strict settings: step 9 `set -uo pipefail` and
steps 6-7 `set -o pipefail` (no `-e`) so smoke polling can capture failures itself —
documented behaviour, not a defect.

## Net result

HEAD (and queued `145aa35`) are clean: step-10 fix present, all 9 `run:` blocks
`bash -n` rc=0, version triple consistent, no cancellation risk, uploads correct,
no GNU-only hazards. But queued `2ee3fbc` (run `48124841869`) still carries the
pre-fix nested-quote line and `bash -n` rc=2 on step 10, so that run will die
repo-side as soon as a macOS runner takes it. Fix path (out of scope for this file):
re-run that workflow on a descendant of the fixed tree (e.g. HEAD), do not wait
for `2ee3fbc` to go green.

Test scale: static file checks only (`git show` + PyYAML + `bash -n` per block),
no runner, no downloads, no live GitHub API polling per instructions.

HEAD WORKFLOW DRY-RUN: FAIL (defects: queued run 48124841869 on 2ee3fbc will die at step 10 — its VER line `VER="$(python -c "import re; t=open('pyproject.toml').read(); import tomllib; print(tomllib.loads(t)['project']['version']) if hasattr(__import__('tomllib'), 'loads') else '?')"` fails `bash -n` with rc=2 `syntax error near unexpected token '('`; HEAD 23a87b1 and queued 145aa35 are clean)
