# Release evidence check: R-030 and R-044

Verifier: verify-release-evidence. Scope: file inspection only. No installs, no builds, no network, and **no CI runs were triggered or inspected**. Nothing here marks R-030 or R-044 as verified.

## Per-item verdicts

| Item | Evidence path (line clues) | Verdict | Note |
|---|---|---|---|
| Linux/macOS/Windows matrix defined in package.yml | `.github/workflows/package.yml` L1-2, L29-32 (push to main + workflow_dispatch); `docs/phase-1-platforms.md` L20-22 | not-yet | Workflow exists. No run exists to show it is green. |
| Cross-platform run URLs for package.yml | none found in repo | missing | No `actions/runs/<id>` link in any doc searched. |
| SHA-256 sidecar generation in CI | `package.yml` L94-103 (hashlib, writes `{f}.sha256`) | not-yet | Real code, but never executed in a run. |
| Workflow artifact upload | `package.yml` L146-153 (`upload-artifact@v4`, `dist/*.sha256`) | not-yet | Real step, no artifact link recorded. |
| macOS app workflow (R-044) exists | `.github/workflows/macos-app.yml` L7, L16 (`runs-on: macos-latest`), L29-32 triggers | not-yet | Real workflow file. |
| macOS app workflow run URL | none in repo; `docs/macapp-evidence.md` L65-71 says "Not yet run. No run URL exists" | missing | **No macOS Actions run URL exists.** |
| macOS log excerpt | `macos-app.yml` L46-48, L62-66 (headless `--help`, SHA256 echo) | missing | Steps are defined; no log excerpt has been captured. |
| Local Linux structure test (R-044) | `docs/macapp-evidence.md` L32-41 | verified (structure only) | Honest limit: this is not a macOS run. |
| Homebrew formula real URL | `formula/mixer.rb` L41 `url "TO_BE_STAMPED_URL"` | missing | Placeholder. |
| Homebrew formula real sha256 | `formula/mixer.rb` L42 `sha256 "TO_BE_STAMPED_SHA256"` | missing | Placeholder. Header L12-22 says a release URL is needed first. |
| release/ directory | `release/SUMMARY.md`, `release/install.json`, `release/install_check.sh`, `release/assets/mixer-0.1.1-py3-none-any.whl`, `release/snapshots/*.png` | not-yet | Contains a 0.1.1 wheel and install check, but no `.sha256` sidecar and no GitHub release link in the files. |
| Local checksum sidecar for 0.1.0 | `dist/mixer-0.1.0-py3-none-any.whl.sha256` (+ wheel) | not-yet | File exists locally. I did not confirm the hash matches the wheel in this check. |
| Published GitHub release v0.1.0 / v0.1.1 | `.tyrell/tasks/ba4a54ba9350.md` L87-94 (publisher log: "Published release v0.1.0 / v0.1.1 ... /releases") | missing | Log claim only. It has no tag-specific URL. Local `git tag` shows v0.1.0 only. `docs/phase-1-platforms.md` Section 5 says native CI and publication were not done. I could not reach GitHub to confirm. |
| Windows evidence | none (`package.yml` L22 matrix entry only) | missing | No run, no log, no artifact. |
| Would the runs be green? | — | not-yet | Unknown. They have never been dispatched. Linux-only local tests do not prove macOS or Windows. |

## Summary answers
1. **Are macOS/Linux/Windows Actions runs green and linked?** No. No run URL for any OS is recorded in the repo.
2. **Do published checksums exist?** Only a local 0.1.0 sidecar in `dist/`. The 0.1.1 wheel in `release/assets/` has no sidecar. No published checksum link is recorded.
3. **Homebrew formula real?** No. URL and sha256 are `TO_BE_STAMPED` placeholders (`formula/mixer.rb` L41-42).
4. **Does a macOS Actions run URL exist for macos-app?** **No.** `docs/macapp-evidence.md` L65-71 states this, and I found no URL elsewhere.

## Conflicts noted
- Publisher log (`.tyrell/tasks/ba4a54ba9350.md` L89, L94) claims releases were published. `docs/phase-1-platforms.md` and the placeholder formula say they were not. This needs a direct check on GitHub.
- `REQUIREMENTS.md` L299 (R-030) and L447/L458 (R-044) are still `[~]` in_progress. That matches the evidence.

## Not done
- No CI run was triggered or read.
- No hash comparison was run between the sidecar and the wheel.
- No GitHub API or release page was fetched.
