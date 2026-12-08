# R-044 workflow audit — .github/workflows/macos-app.yml (static only)

Scope: static audit only, no macOS run, no downloads, no full test suite/build.
Date/method: YAML parsed with PyYAML (available); every `run:` block checked
with `bash -n`; `python3 -m py_compile` on `mixer/app_main.py`,
`tools/make_app.py`, `mixer/serve_api.py`; `--help` on both CLIs;
flags/paths/versions cross-checked against argparse + `pyproject.toml` +
`mixer/__init__.py` + `mixer/serve_api.py` + `mixer/ui/index.html`.

Result: **12/13 steps PASS, 1/13 FAIL (critical)**. The FAIL is in the zip/
checksum step and blocks the clean-folder smoke and both artifact uploads.
No other repo-side runtime failure found.

## Counts

- Steps checked: 13 (2 `uses:` + 11 `run:`)
- PASS: 12, FAIL: 1, WARN/info (non-blocking): 2 (`on:` YAML 1.1 quirk,
  absent `timeout-minutes`/`concurrency`, checksum filename is
  `.zip.sha256` sidecar not `SHA256SUMS` — see notes)

## Step table (file:line = .github/workflows/macos-app.yml)

| # | Step | Verdict | Evidence |
|---|------|---------|----------|
| 1 | Check out repository | PASS | L33-34 `actions/checkout@v4`; repo files present |
| 2 | Set up Python 3.11 | PASS | L36-39 `actions/setup-python@v5`, `python-version: "3.11"` (tomllib built-in, see FAIL note) |
| 3 | Install PyInstaller, numpy and build | PASS | L41-46 `pip install "pyinstaller>=6,<7" numpy build`; imports check |
| 4 | Build wheel | PASS | L48-52 `python -m build --wheel --outdir dist`, expects `dist/mixer-0.2.0-py3-none-any.whl`; matches `pyproject.toml:7` `version = "0.2.0"`, `name = "mixer"` |
| 5 | Build macOS app with tools/make_app.py | PASS | L54-62 `python tools/make_app.py --version 0.2.0`; `--version` is real (`tools/make_app.py:177`), other flags not used; version matches `pyproject.toml:7` + `mixer/__init__.py:14` `__version__ = "0.2.0"`; fallback grep guards PyInstaller path |
| 6 | Evidence — bundle executable is Mach-O | PASS | L64-71 `file` + `grep -q "Mach-O"` on `dist/MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer` — path matches `tools/make_app.py` output |
| 7 | Evidence — bundle size (enforced minimum) | PASS | L73-83 `stat -f%z` (macOS-correct, GNU fallback), thresholds 10240 KiB / 10 MB |
| 8 | Launch smoke — app serves UI and /api/session | PASS | L84-107: flags `--headless --no-open --host 127.0.0.1 --port 0 --ready-file` all real (`mixer/app_main.py:70-80` argparse; `--help` verified exit 0); GET / 200 + `<title>Multitrack AI Mixer</title>` matches `mixer/ui/index.html`; `/api/session` returns `{"session":…,"tracks":…}` (`mixer/serve_api.py:88-91`), assert `'session' in d or 'tracks' in d` passes; cleanup L106: `kill -TERM`, poll 50×0.1s, `kill -9` escalation, `wait` + exit-0 assert matches SIGTERM handler (`mixer/app_main.py:109-113`) |
| 9 | Launch smoke — no system python3 in PATH | PASS | L108-133: restricted `SAFE_PATH` symlink dir, `command -v python3` guard, same real flags, `/bin/sleep` (macOS-correct), same TERM→poll→`kill -9` cleanup L132 |
| 10 | Evidence — zip name, sha256 and sidecar | **FAIL** | L144-158 — see Runtime risks #1 |
| 11 | Clean-folder smoke of the macOS zip | PASS* | L160-183: hardcoded `dist/mixer-0.2.0-macos.zip` (matches `tools/make_app.py:221` `f"mixer-{version}-macos.zip"`), `ditto -x -k` (macOS-correct), Mach-O check, `--help` exit 0 + `--ready-file` grep (real flag). *Unreachable in practice because step 10 fails first |
| 12 | Upload smoke logs | PASS | L185-196 `actions/upload-artifact@v4`, `if: always()`, `if-no-files-found: warn` |
| 13 | Upload macOS app artifact | PASS* | L198-204 uploads `dist/mixer-0.2.0-macos.zip` + `.sha256`, `if-no-files-found: error`. *Will fail at runtime because step 10 never creates the `.sha256` sidecar |

Other checks:

- YAML parses cleanly with PyYAML; 13 steps enumerated. Note: PyYAML (YAML 1.1)
  reads the `on:` key as boolean `True` — GitHub Actions handles this correctly,
  not a runtime risk.
- `bash -n` on every extracted `run:` block: 10/11 pass; step 10 fails
  (`syntax error near unexpected token '('`, rc=2).
- `python3 -m py_compile mixer/app_main.py tools/make_app.py mixer/serve_api.py`: OK.
- `python3 mixer/app_main.py --help` and `python3 tools/make_app.py --help`: exit 0, flags match.
- Version consistency: `pyproject.toml:7` = `mixer/__init__.py:14` = workflow
  hard-coded `0.2.0` = `tools/make_app.py:221` zip name. PASS.
- Checksum: step 10 (L155-157) generates a per-zip sidecar
  `mixer-${VER}-macos.zip.sha256` via `shasum -a 256` and verifies with
  `shasum -a 256 -c` — functionally covers the zip, but filename is
  `.zip.sha256`, not `SHA256SUMS`. Info only; artifact upload expects the sidecar.
- `timeout-minutes` / `concurrency`: both absent from the job/workflow.
  Default GHA job timeout (360 min) will not self-cancel a queued job too fast;
  no `cancel-in-progress`, so queued runs are not cancelled. Sane per brief, no guard needed.

## Runtime risks (would fail on macOS)

### 1. CRITICAL — step 10, L148: bash syntax error, job dies before zip evidence/clean smoke/artifacts

Line 148:

```bash
VER="$(python -c "import re; t=open('pyproject.toml').read(); import tomllib; print(tomllib.loads(t)['project']['version']) if hasattr(__import__('tomllib'),'loads') else re.search(r'version\s*=\s*"([^"]+)"', t).group(1)")"
```

The nested double quotes inside `r'version\s*=\s*"([^"]+)"'` terminate the
outer `python -c "..."` string, so bash sees a bare `(`. Verified locally:
`bash -n` rc=2, `syntax error near unexpected token '('`. On the runner
(`shell: bash`, L27) this step fails immediately; steps 11–13 then run on a
missing `.sha256` sidecar, and step 13 (`if-no-files-found: error`) fails too.
The zip itself would exist (created by `tools/make_app.py`), but no evidence,
no clean-folder smoke, no artifact.

Exact fix (`.github/workflows/macos-app.yml`, replace L148 with a
single-quoted, quote-safe probe — setup-python is 3.11 so `tomllib` exists, no
regex fallback needed):

```bash
VER="$(python -c 'import tomllib; print(tomllib.loads(open("pyproject.toml","rb").read())["project"]["version"])')"
```

Optional hardening: add `set -euo pipefail` (step currently only has
`set -o pipefail`, L146) so an empty `$VER` fails loudly instead of probing
`dist/mixer--macos.zip`.

No other runtime risks found. Everything else (flags, paths, versions,
Mach-O/size gates, both launch smokes incl. python3-removed repeat,
TERM→poll→kill-9 cleanup, clean-folder `ditto` smoke) matches the repo.

## What was NOT done

No macOS run, no PyInstaller build, no full test suite (per brief: static
only, small/fast checks). macOS-specific behaviour (Mach-O, `ditto`,
`stat -f%z`) verified by code/flag inspection, not execution.
