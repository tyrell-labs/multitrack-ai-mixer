# CI / release audit: R-030 and R-044 (read-only)

Auditor: AUDIT-R030-R044. Scope: file inspection plus one local run of `release/install_check.sh`. No CI was triggered, no browser was used, no code was changed. Verdicts below are PASS / FAIL / GAP. Line numbers are as read; where I did not re-read a line, I say so.

## R-030 "done when" elements

| Element | Verdict | Evidence / reason |
|---|---|---|
| Linux, macOS and Windows Actions runs are green and linked | GAP | `.github/workflows/package.yml` L48 defines `[ubuntu-latest, macos-latest, windows-latest]`. Triggers are L15-17 (push to main, workflow_dispatch). No `actions/runs/<id>` link exists in the repo. The workflow was never run from here (no GitHub access). |
| Checksums published | GAP | `dist/mixer-0.1.0-py3-none-any.whl.sha256` exists locally (08b32798...). I did not recompute its hash. The CI sha256 step is not confirmed by me at a line number. No checksum is attached to a published release from this repo. |
| Homebrew formula has real URL and sha256, not placeholders | FAIL | `formula/mixer.rb` still holds `TO_BE_STAMPED_URL` / `TO_BE_STAMPED_SHA256` (line numbers as reported by the other verifier, `docs/release-evidence-check.md`; I did not re-confirm). It cannot be filled until a tagged wheel URL exists. |
| macOS run URL and log excerpt | GAP | `.github/workflows/macos-app.yml` runs on `macos-latest` and is `workflow_dispatch` only. `docs/macapp-evidence.md` says "Not yet run. No run URL exists." |
| Linux/Windows smoke evidence | GAP | Only the configured matrix exists. No run output. |

## R-044 "done when" elements

| Element | Verdict | Evidence / reason |
|---|---|---|
| macOS Actions run green and linked, with log excerpt | GAP | Same as above. `macos-app.yml` has never been dispatched. |
| `.app` inside a `*-macos*.zip` | GAP | `tools/make_app.py` L2, L16, L32 set `ZIP_NAME = "MultitrackAIMixer-macos.zip"`, so the naming is correct in code. No zip has been built or attached: `release/assets/` contains only `mixer-0.1.1-py3-none-any.whl`. |
| `release/install_check.sh` passes on a clean folder | PASS (local, partial) | I ran it from `/tmp` against `release/assets/mixer-0.1.1-py3-none-any.whl`. Output: "install check passed: mixer-0.1.1-py3-none-any.whl", exit 0. This is a local run, not a macOS/Windows run, and I did not check that the venv is clean. |

## Release state (from the publisher log, not independently verified)

- `git tag` shows `v0.1.0`. The publisher task log (`.tyrell/tasks/ba4a54ba9350.md`) reports releases v0.1.0 and v0.1.1 published on GitHub. I did not open those release pages.

## User action needed (blocker)

1. Open https://github.com/tyrell-labs/multitrack-ai-mixer/actions, pick "Package" and "macOS app", and click "Run workflow" on the main branch. This needs repo write access. The sandbox has no GitHub access.
2. Copy each green run URL (ubuntu, macos, windows legs of Package, plus macOS app) and the artifact links into `docs/macapp-evidence.md` and this file.
3. Download the `*-macos*.zip` artifact and attach it to the release. Compute `sha256sum` and attach the checksum next to the wheel.
4. Once a tagged wheel URL exists, fill the `formula/mixer.rb` url and sha256 with those values, then run `brew test` on a Mac.

## Summary

R-030 and R-044 are NOT verified. The only passing item is the local `install_check.sh` run. Everything requiring a real Actions run, a published zip, or a stamped formula is still missing.
