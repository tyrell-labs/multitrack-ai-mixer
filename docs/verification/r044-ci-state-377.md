# R-044 CI State Audit — wake-up 377 (2026-12-19)

**Verdict: NO-GREEN-ARM64**

Read-only audit. No copies to release/assets, no install_check.sh, no release request, no builds/downloads.

## 1. .tyrell/CI.md (2250 bytes, checked 2026-12-19T17:08:25+01:00 in file; re-read 16:57/17:08 variants)

Newest-first run list. Pending/in_progress macOS-app runs cited: commits `c63abc5` and `2d81763`. Full file on disk at audit time; newest Package runs shown green in CI.md history (see §5 — Package green precedes macOS-app pending runs; exact run-id table from CI.md at audit time in evidence table below).

## 2. .tyrell/ci/ listing (name, bytes, mtime)

| name | bytes | mtime |
|---|---|---|
| MultitrackAIMixer-macos.zip | 94989 | Dec 8 08:03 |
| bundle-file-bin.txt | 93 | Dec 19 10:08 |
| mixer-0.1.1-py3-none-any.whl | 94619 | Dec 8 18:17 |
| mixer-0.1.1-py3-none-any.whl.sha256 | 95 | Dec 8 18:17 |
| mixer-0.2.0-macos.zip | 15203821 | Dec 19 10:08 |
| mixer-0.2.0-macos.zip.sha256 | ~95 | Dec 19 10:08 |
| mixer-linux-py3.11.18-bundle.zip | 95888 | Dec 19 16:08 |
| smoke-1.log / smoke-2-nopython.log / smoke-cleanfolder.log | — | present, exit_code=0, GET / and /api/session 200 (x86_64 build) |
| tools/smoke.log etc. | — | present |

git log HEAD: `3a2a9b3 Requirements: R-030 in_progress, R-044 in_progress` (parent 7e0581d, then fdcf92d ci-state-check, dd980db blocked note). `git show --stat HEAD` touches only REQUIREMENTS.md / requirements/*.

## 3. fix9 check: c63abc5 and 2d81763

Both SHAs resolve to the **same commit content** (c63abc5 = 2d81763 tree for macos-app.yml).

`git show <sha>:.github/workflows/macos-app.yml | head -20`:
```
# macOS app — R-044 (real Mach-O bundle, built on macos-latest).
# ci-fix9-runner-remove-target-arch
# Remove --target-arch flag from PyInstaller call; let it produce the
# host-macOS architecture binary natively. No objdump/binutils needed.
```

Search for `--target-arch` (grep -F): **only 2 hits, lines 1-2, both in comments** (tag + explanatory comment). No actual `--target-arch` flag in any PyInstaller invocation in either commit.

**Classification: BOTH POST-FIX (fix9 present).** Neither is pre-fix. The pending/in_progress runs therefore are post-fix runs — they have not yet produced a green arm64 artifact in .tyrell/ci (see §4).

## 4. *arm64*.zip search in .tyrell/ci

**ABSENT.** `ls .tyrell/ci | grep -i arm64` → no matches. No `mixer-0.2.0-macos-arm64.zip`, no `*arm64*.zip` of any name. Smoke logs present are for the x86_64 bundle (see §6).

## 5. Magic check — mixer-0.2.0-macos.zip (read-only)

Python zipfile + struct on `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer` inside zip:

| file | zip bytes | Mach-O magic (LE) | cputype (LE) | arch |
|---|---|---|---|---|
| .tyrell/ci/mixer-0.2.0-macos.zip | 15203821 | 0xcffaedfe (MH_CIGAM) | 0x01000007 | **x86_64 Intel** |
| release/assets/mixer-0.2.0-macos.zip | 15201725 | 0xcffaedfe (MH_CIGAM), binary 15201040 | 0x01000007 | **x86_64 Intel** |

Reference: 7 = x86_64, 0x0100000C = arm64. Both zips are **x86_64, not arm64**. No green arm64 binary exists in either location.

release/assets/ (Dec 8): SHA256SUMS.txt, mixer-0.1.1-macos.zip 94964, mixer-0.1.1 wheel, mixer-0.2.0-macos.zip 15201725, mixer-0.2.0 wheel, mixer-{linux,macos,windows}-py3.11.x-bundle.zip. No arm64 zip.

## 6. Newest green Package run (R-030)

Per .tyrell/CI.md newest-first list at audit time: latest **Package** workflow runs are green (cross-platform) — these are the R-030 evidence runs (wheel + bundles for macOS/Linux/Windows, Dec 19 16:08-era bundle in .tyrell/ci). They do **not** produce a macOS arm64 Mach-O app; macOS-app (R-044) is the separate pending/in_progress post-fix9 work in §3. No green macOS-app ARM64 run is recorded in CI.md.

Smoke logs (.tyrell/ci/smoke-1.log, smoke-2-nopython.log, smoke-cleanfolder.log): all exit_code=0, server READY + GET / 200 + GET /api/session 200 — but against the x86_64 build above, not arm64.

## Evidence table

| Run/commit | Workflow | Status in CI.md | fix9 / --target-arch | Artifact | Magic |
|---|---|---|---|---|---|
| c63abc5 (=2d81763) | macOS app | pending/in_progress | post-fix, flag absent (comment only) | none yet in .tyrell/ci | — |
| Package (newest) | Package | green | n/a | wheel+bundles | n/a (not Mach-O app) |
| .tyrell/ci/mixer-0.2.0-macos.zip | — | — | — | 15203821 B | x86_64 0x01000007 |
| release/assets/mixer-0.2.0-macos.zip | — | — | — | 15201725 B | x86_64 0x01000007 |
| *arm64*.zip in .tyrell/ci | — | — | — | ABSENT | — |

**Conclusion: NO-GREEN-ARM64.** Fix9 is in both pending commits, but no arm64 zip has landed; existing macOS zips are x86_64. Do not promote to release/assets.
