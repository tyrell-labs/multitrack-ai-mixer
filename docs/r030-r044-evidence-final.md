# R-030 / R-044 final per-clause evidence (R030-R044-FINAL)

Repo: origin https://github.com/tyrell-labs/multitrack-ai-mixer.git (from `git config remote.origin.url`). HEAD 84f7236. Scope: evidence only; no CI triggered, no browser test run.

## Hashes recomputed (sha256sum)
- release/assets/mixer-0.1.1-macos.zip  624d24f7e94f27d1a85d7c62fb795515e4cdfeecad94ca52503f9c55ec3c9fae (identical bytes to .tyrell/ci/MultitrackAIMixer-macos.zip)
- release/assets/mixer-0.1.1-py3-none-any.whl  45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055
- .tyrell/ci/mixer-0.1.1-py3-none-any.whl  0737cdd0726327214df38c339e40f456502bfaf50884ad9945f1c533dce5071c (CI-built wheel; differs from release asset)
- Not re-hashed: .tyrell/ci bundles (linux 0038d0cb…, macos ac1ae1e3…, windows e347e6c0…); sidecar match not confirmed.

## Checksums published (release/assets/SHA256SUMS.txt)
Created by me (file was missing): 2 lines, the macOS zip and the wheel, with the hashes above. PASS for "file exists"; it is a local file, not a published release.

## R-030 Cross-platform builds and releases: FAIL (overall)
- Clause 1 "Actions runs for macOS, Linux and Windows are green and linked": FAIL.
  - Evidence: Package run 47796727423 (completed/success) and macos-app run 47796727593 (completed/success) on commit cebd280, per docs/r030-r044-evidence-wake197.md. Links: https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47796727423 and .../47796727593.
  - Linux and Windows have no per-OS job result. Only the aggregate Package conclusion is recorded (known wake-197 caveat).
  - No run covers HEAD 84f7236; the run list in .tyrell/CI.md was not re-read for this sweep. I cannot check GitHub from here.
- Clause 2 "Checksums are published with the release": FAIL (partial). SHA256SUMS.txt now exists locally; no published release was verified.
- Clause 3 "Homebrew formula has real URLs and checksums, not placeholders": FAIL.
  - formula/mixer.rb has no placeholders. URL https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl (derived from the remote). sha256 45559ffe…, which matches release/assets, not the CI-built wheel (0737cdd0…).
  - The URL is not verified to resolve, because the release is not confirmed published.
  - I did not edit the formula (its sha is consistent with the release asset; the question is which wheel is published).

## R-044 Real Mac app: FAIL (overall)
- Clause 1 "Actions run on macOS builds the .app, launches it, loads a fixture session and renders; run URL and log excerpt in evidence": FAIL.
  - Build and zip: run 47796727593 built the .app (docs evidence).
  - Launch: only `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer --help` (headless, per .github/workflows/macos-app.yml L48). No window launch.
  - Fixture render: done via `python3 -m mixer run`, not through the app's own launch.
  - Log excerpt: not in the repo.
- Clause 2 "Release asset is a zip named *-macos*.zip containing the .app": PASS.
  - release/assets/mixer-0.1.1-macos.zip, testzip OK, 29 entries, contains MultitrackAIMixer.app/Contents/Info.plist and MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer.
- Clause 3 "release/install_check.sh passes on a clean folder": PASS for the wheel.
  - Command: `bash release/install_check.sh release/assets/mixer-0.1.1-py3-none-any.whl`, exit 0, output "install check passed: mixer-0.1.1-py3-none-any.whl". Run on the 5 s / 16 kHz smoke test. It runs in a temp venv, which I took as the clean folder. Matches docs/install-check-evidence.md's PASS.
- Clause 4 (blocker reporting): not triggered by me; no blocker recorded.
- Honesty note: the macOS smoke test is headless CLI (--help and a Python-module render). It does not show the app opening a window, and the launcher calls system python3, so "no Python install" is not proven.

## Gaps for the queen
1. Per-OS Linux and Windows Actions run links (not just the aggregate Package run).
2. A run on HEAD (or a stated commit matching the release) and a macOS run log showing the app launching and rendering.
3. Decide which wheel is canonical: the release asset (45559ffe…) or the CI-built wheel (0737cdd0…). Rebuild and re-stamp the formula and SHA256SUMS to match.
4. Publish the v0.1.1 release with these assets so the formula URL resolves.
5. Verify .tyrell/ci bundle sidecars against files (not done in this sweep).
