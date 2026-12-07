# R-030 / R-044 CI evidence (wake 197)

Scope: read-only write-up. No code changes, no commits, no CI triggered, no browser, no network.
Sources: `.tyrell/CI.md` (workflow-level status only), `.tyrell/ci/MultitrackAIMixer-macos.zip`, `.github/workflows/macos-app.yml`, `.github/workflows/package.yml`, `release/assets/`.

## Newest green runs (commit cebd280, 2026-12-07T10:06:18Z)

| Workflow | Run id | Status | Link |
|---|---|---|---|
| Package | 47796727423 | completed/success | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47796727423 |
| macos-app | 47796727593 | completed/success | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47796727593 |

Newer runs (b5a2e20, 9517181) are still queued in CI.md and are not evidence.

Per-platform status:
- **macOS**: covered by macos-app 47796727593 (green). Package run 47796727423 is green as a whole.
- **Linux**: Package is a matrix over ubuntu/macos/windows, but CI.md records only the workflow conclusion. I did not open per-job results, so Linux green is NOT individually evidenced.
- **Windows**: same as Linux. NOT individually evidenced.

## R-030 (Cross-platform builds and releases), status in_progress

| Done-when | Evidence | Verdict |
|---|---|---|
| Actions runs for macOS, Linux, Windows are green and linked | Package 47796727423 (green, matrix) and macos-app 47796727593 (green). Per-OS job links not obtained. | Partly. macOS yes. Linux and Windows only via the aggregate Package run. |
| Checksums published with the release | No release cut. The sha256 of the Mac zip is below. No checksum file in release/assets/. | Not done. |
| Homebrew formula has real URLs and checksums | Not checked by me. The requirement says a formula stamp was merged in 9517181. | Not verified here. |

## R-044 (Real Mac app), status in_progress

Mac zip: `.tyrell/ci/MultitrackAIMixer-macos.zip`
- Size: 91455 bytes
- sha256: 624d24f7e94f27d1a85d7c62fb795515e4cdfeecad94ca52503f9c55ec3c9fae
- Contents: `MultitrackAIMixer.app/` with Info.plist, `Contents/MacOS/MultitrackAIMixer` (bash launcher), `Contents/Resources/README.txt`, and `Contents/Resources/mixer-payload/` (Python package).
- The launcher calls `python3 -m mixer` from the system Python. It is not self-contained.

Build and smoke step in macos-app.yml (run 47796727593):
- Builds the wheel and runs `tools/make_app.py`.
- Runs `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer --help | head -20` (headless).
- Renders a tiny synthetic fixture through `python3 -m mixer run`.

Release asset check: `release/assets/` holds only `mixer-0.1.1-py3-none-any.whl`. There is NO `*-macos*.zip` there. Verified. The zip copy is deferred to the release cut, and no release was cut.

## What the CI evidence proves
- The macOS runner built the .app bundle and the zip, and the `--help` entrypoint ran headless.
- The fixture render ran through the Python module on that runner.

## What it does NOT prove
- It does NOT prove the .app opens its own window or serves the UI. Only `--help` and a headless render ran.
- It does NOT prove "no Python install": the launcher depends on system `python3`.
- It does NOT prove the bundle works on a clean Mac or on Intel and Apple silicon.
- Log excerpts were not collected, which R-044 requires. I did not open the logs.
- `release/install_check.sh` was not run.
- Linux and Windows green are not individually evidenced (see above).

## Verdict
- Now evidenced: macOS build and headless smoke on cebd280 (run links above), zip sha256 and size, and the absence of a macOS zip in release/assets/.
- Still waiting: per-OS Linux and Windows job links, log excerpts for R-044, a GUI or window launch test, a self-contained app, the release cut with checksums, the Homebrew check, and install_check.sh. These need a future push, CI run, or release step.
