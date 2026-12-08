# R-044 — pending macOS evidence (0.2.0)

Status: **PENDING — no macOS evidence claimed in this change.**

## What this change did (local, on Linux)

- Version bump 0.1.1 -> 0.2.0 in live files only:
  `pyproject.toml`, `mixer/__init__.py` (`__version__`), `README.md`,
  `release/SUMMARY.md`, `release/install.json` (tag `v0.2.0`,
  `mixer-0.2.0-macos.zip`), `formula/mixer.rb` (`version` + release URL).
  Historical `docs/verification/*`, `release/assets/mixer-0.1.1-*` and
  tagged-release records were deliberately not rewritten.
- Rewrote `.github/workflows/macos-app.yml` for R-044: `macos-latest`,
  Python 3.11, `pyinstaller>=6,<7` + numpy + build, wheel build,
  `python tools/make_app.py`, loud failure on system-python3 fallback,
  `file` Mach-O check, `du -sh`, `mixer-0.2.0-macos.zip` + sha256 sidecar,
  bundle `--help` launch smoke, artifact upload. Triggers kept:
  push to `main` + `workflow_dispatch`.

## What is NOT proven yet

- No macOS run has happened for 0.2.0. Mach-O output, bundle size,
  zip sha256 and launch smoke must come from the CI run after push.
- This CI proves a real Mach-O bundle + headless launch only. It does
  **not** prove a double-click GUI window (play/waveforms/menus) — that
  needs a manual/real-Mac check or a GUI-capable runner.
- `formula/mixer.rb`: the `sha256` still corresponds to the 0.1.1 wheel
  and must be restamped with the real 0.2.0 wheel hash from CI before
  `brew install` will work. It was not invented here.
- Depends on the parallel task's `tools/make_app.py` PyInstaller change:
  until that lands, the new workflow's Mach-O check will (correctly) fail
  on the old bash launcher.

## Evidence to attach when CI is green

Run URL/ID, `file` Mach-O line, `du -sh` output, zip name + sha256,
and the uploaded artifact name — then update this file.

## 2026-12-08 — locally built 0.2.0 wheel (release-kit fix)

- Wheel: `release/assets/mixer-0.2.0-py3-none-any.whl` built locally with `python3 -m build --wheel` (no download, no invention).
- Real sha256: `ee917bf4013ad30575fb1d6e9aa9295fed9689f4df138d2d788a82db2c723731` (same hash now stamped in `formula/mixer.rb`; verified with `shasum -a 256` and `shasum -c release/assets/SHA256SUMS.txt`).
- Contents verified: zip namelist starts with `mixer/__init__.py, mixer/__main__.py, ...`; `mixer/__init__.py` inside has `__version__ = "0.2.0"` and dist-info METADATA `Version: 0.2.0`.
- install_check: `bash release/install_check.sh release/assets/mixer-0.2.0-py3-none-any.whl` — exit 0, last lines: `imported from /tmp/tmp.../site/mixer/__init__.py` / `install check passed: mixer-0.2.0-py3-none-any.whl`.
- `release/SUMMARY.md` corrected: 37 of 38 verified, R-044 not verified; no "Mac app" claim. `release/assets/SHA256SUMS.txt` regenerated from disk (includes the 0.2.0 wheel; no 0.2.0 macos zip listed — it does not exist).
- Still pending (only from macOS CI): run URL/log excerpt, Mach-O `file` output, bundle size (`du -sh`), no-system-python3 launch smoke, and `mixer-0.2.0-macos.zip` produced by CI. Old 0.1.1 macos zip files in `release/assets/` are kept untouched and are not presented as 0.2.0.
