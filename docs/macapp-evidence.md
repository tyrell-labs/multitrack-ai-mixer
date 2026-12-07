# R-044 macOS app — build evidence (honest)

Date: 2025-12-07 (agent run MACAPP-R044). This file is the evidence record for
R-044's share of the work: `tools/make_app.py` (new), `.github/workflows/macos-app.yml`
(new), this file (new). It does **not** claim R-044 is verified.

## Files delivered (scope: exactly these three, nothing else touched)

- `tools/make_app.py` — stdlib-only bundle builder. Builds `MultitrackAIMixer.app`
  (Info.plist, `Contents/MacOS/MultitrackAIMixer` launcher script, `Contents/Resources/README.txt`,
  optional `Contents/Resources/mixer-payload/`) and zips it as `MultitrackAIMixer-macos.zip`
  with a SHA-256 line printed. Two payload modes:
  - `--wheel dist/*.whl`: unzips the wheel into `Resources/mixer-payload/` (the CI path).
  - no `--wheel` (local/dev): copies the `mixer/` source package from the repo.
  Flags: `--out`, `--version`, `--arch` (default `universal2`), `--bundle-id`, `--min-macos`.
- `.github/workflows/macos-app.yml` — `workflow_dispatch` only; runs on `macos-latest`;
  Python 3.11; installs deps; builds the wheel; runs `tools/make_app.py --wheel`;
  headless-proves the bundle by executing the launcher script with `--help`
  (works in CI without a GUI/display server); synthesises a tiny fixture
  (`python -m mixer synth --out /tmp/fixture --duration 2 --seed 0`) and renders
  (`python -m mixer run --stems /tmp/fixture --out /tmp/mixout`), then prints a log
  excerpt and uploads `MultitrackAIMixer-macos.zip` as artifact
  `MultitrackAIMixer-macos-<run_id>`. Unsigned-build note: ad-hoc `codesign -`
  is best-effort (`|| true`); the ZIP is not notarised, and right-click
  "Open" may be needed on first run (Gatekeeper). No `open` is used in CI because
  it needs a GUI session.
- `docs/macapp-evidence.md` — this file.

Not touched: `mixer/` code, `mixer/report.py`, `tests/`, `docs/usability/`,
`.github/workflows/package.yml` (R-030), and everything else.

## Local Linux structure test (real result, 2025-12-07)

Host: Linux, Python 3.12.3, `/work` repo, tiny scale (default payload = 13-file
`mixer` package, ~88 KB zip). Command:

```
python3 tools/make_app.py --out /tmp/makeapp-test
```

Result: **PASS (structure only, on Linux)**.

- `.app` tree: `Contents/Info.plist`,
  `Contents/MacOS/MultitrackAIMixer` (mode 0755, executable),
  `Contents/Resources/README.txt`, `Contents/Resources/mixer-payload/mixer/*`
  (13 files). ZIP: `MultitrackAIMixer-macos.zip` (28 files, every entry under
  `MultitrackAIMixer.app/`).
- SHA-256 of that locally built zip:
  `02d4d3088160ef787e1896627724de6c66e256d89d0d856c33c979d234cd2a6e`.
- Structure asserted with stdlib (`zipfile` + `plistlib` on the extracted zip):
  ZIP root prefix, required entries present, entry mode of the launcher is
  exactly 0755, `CFBundleIdentifier=com.multitrackai.mixer`,
  `CFBundleExecutable=MultitrackAIMixer`, `CFBundleShortVersionString=0.1.1`
  (read from `mixer/__init__.py`), `LSMinimumSystemVersion=11.0`. All checks passed.
- `tools/make_app.py` passes `python3 -m py_compile`; the workflow YAML parses
  (`jobs: [macos-app]`, `runs-on: macos-latest`).
- Launcher headless proof (on Linux, after `chmod +x` on the Python-extracted
  copy — Python's `extractall` drops exec bits; the ZIP itself carries 0755 and
  macOS `unzip`/`ditto` preserve it):
  `MultitrackAIMixer --help` printed the mixer CLI usage
  (`usage: mixer [-h] {synth,info,detect,run,set,cloud-preview,report,serve} ...`).
- In the built bundle, `CFBundleVersion`/`CFBundleShortVersionString` are
  overridden with the git short SHA when built in CI, so the run is identifiable.

## CI job status

**Not yet run.** No run URL exists: the workflow was committed with this change and
has not been dispatched (and cannot be run from this sandbox — no GitHub access).
The job is expected to run via the Actions tab "Run workflow" (workflow_dispatch);
once run, paste the run URL and artifact link here. Nothing below is claimed until
that happens.

## User blockers / tokens

**None expected for this unsigned workflow.** It needs no signing identity, no
notarisation credentials, no secrets beyond the default `GITHUB_TOKEN`, and no
code-signing licence; that is exactly the trade-off that the bundle is unsigned
(see the Gatekeeper note above). If a future release wants a signed, notarised
build (e.g. for the Homebrew cask's `quarantine`/Gatekeeper-clean install), it
will need an Apple Developer ID certificate + notary credentials provided by the
user — that is out of scope for this unsigned workflow and is **not** a blocker
for running it.

## What was NOT done here (so no one over-reads this file)

- macOS was never run: no `.app` was opened with `open`, no GUI window appeared,
  no double-click test happened. The macOS proof is the CI job, which is pending.
- The wheel path (`--wheel`) is exercised only in CI; locally only the source-tree
  fallback was tested (no CI wheel was available to unpack here).
- Synthetic fixture: only the tiny 2 s / 16 kHz default used by `mixer synth` in
  CI; no real song was rendered through the app here.
- R-044 as a whole (real Mac, window, render audible) remains unverified.
