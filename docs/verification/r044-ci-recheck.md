# R-044 CI recheck — read-only evidence check (tiny scale: no builds, no downloads, no app run)

**Verdict: R-044 NOT VERIFIED.** The two newest macOS App runs on this branch
are still `queued` and have produced no logs or artifacts; no `done when`
bullet is proven. No result from a queued run is claimed anywhere below.

Method: read-only inspection only (no builds, no downloads, no run of the
app, no edits except this file). Evidence for every claim is a run id/link
from `.tyrell/CI.md` or an explicit on-disk path + exact byte size.

Note: the requested path `/workspace/.tyrell/CI.md` does not exist; the CI
file actually read is `/work/.tyrell/CI.md` (`.tyrell/CI.md` in the repo).

## 1. CI state (fresh, from `.tyrell/CI.md`)

Header verbatim: **checked 2026-12-08T18:18:56+01:00** (`.tyrell/CI.md:2`).

Newest 6 runs, verbatim from `.tyrell/CI.md` (newest first):

| Run id | Status/result | Workflow | Commit | Time (UTC) | Link |
|---|---|---|---|---|---|
| 48115975029 | queued/- | Package | fc74a94 | 2026-12-08T17:15:03Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48115975029 |
| 48115974787 | queued/- | macOS app | fc74a94 | 2026-12-08T17:15:03Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48115974787 |
| 48114824578 | queued/- | macOS app | 846f78f | 2026-12-08T17:09:28Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48114824578 |
| 48114824576 | queued/- | Package | 846f78f | 2026-12-08T17:09:28Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48114824576 |
| 48112617281 | completed/failure | macOS app | ea8d8ef | 2026-12-08T16:58:50Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48112617281 |
| 48112617210 | completed/failure | Package | ea8d8ef | 2026-12-08T16:58:50Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48112617210 |

`queued/-` means the run never started: zero steps, zero logs, zero artifacts.

## 2. HEAD vs run commits

`git log --oneline -3` (HEAD): `6e2d54c` (version: 0.2.0), `fc74a94`
(macos: honest pending note), `846f78f` (version 0.2.0).

- Run 48115974787 (macOS app, `queued`) is on `fc74a94` — **1 commit stale**
  (HEAD is `6e2d54c`).
- Run 48114824578 (macOS app, `queued`) is on `846f78f` — **2 commits stale**.
- **No run is on current HEAD `6e2d54c`.** No completed/successful macOS App
  run exists at any commit in this list.

## 3. Artifacts on disk

`.tyrell/ci/` (names + byte sizes, `ls -la`):

| File | Bytes |
|---|---|
| ci-48112604303.zip | 187 |
| ci-48112604303-0.2.0.log | 30 |
| MultitrackAIMixer-macos.zip | 94989 |
| ci-48115974787.log | 30 |
| ci-48114824578.log | 22 |

The two queued-run logs are 22–30 byte placeholders (no step output), not
real logs. The only macOS zip, `MultitrackAIMixer-macos.zip` (94989 B,
sha256 `ec9f00a5...`), starts with `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`
of **573 bytes — a `#!/usr/bin/env bash` launcher script, not Mach-O**
(315697 ELF ARM64 python314 runtime is bundled alongside it).

`release/assets/` (names + byte sizes, `ls -la`):

| File | Bytes |
|---|---|
| mixer-0.2.0-linux.zip | 998498 |
| mixer-0.2.0-windows.zip | 1466055 |
| mixer-0.1.1-macos.zip | 94989 |
| SHA256SUMS.txt | 781 |
| install.json | 1174 |
| install_check.sh | 1776 |

`find /work -name 'mixer-0.2.0-macos.zip'` → **not found anywhere in the repo**
(only the 0.1.1 macOS zip exists). `release/SHA256SUMS.txt` (781 B, 6 lines)
contains a `0.2.0-linux` and `0.2.0-windows` line but **no `0.2.0-macos` line**
(`grep "0.2.0-macos"` → 0 matches).

## 4. Strict per-bullet R-044 verdicts

| # | R-044 `done when` bullet | Verdict | Evidence / why not |
|---|---|---|---|
| 1 | `file` on `Contents/MacOS` executable shows a Mach-O binary | **NOT PROVEN** | No `file` output exists on disk for any run; runs 48114824578 / 48115974787 are `queued` (`.tyrell/CI.md`, links §1). The only zip on disk (`.tyrell/ci/MultitrackAIMixer-macos.zip`, 94989 B) contains a 573 B bash launcher, not Mach-O (§3). |
| 2 | Bundle `du -sh` shown, real size (tens of MB expected) | **NOT PROVEN** | No `du` output / `size.log` on disk; the 94989 B zip is the bash-launcher bundle (§3), not a tens-of-MB app bundle. |
| 3 | Launch smoke: opens, serves HTTP 200 + window title + `/api/session` works | **NOT PROVEN** | No smoke log on disk; the queued-run logs are 22–30 B placeholders (§3). |
| 4 | Repeat with python3 removed: still opens and works | **NOT PROVEN** | No second-run / python3-removed log on disk; runs queued. |
| 5 | `mixer-0.2.0-macos.zip` shipped + checksums pass in `release/` | **NOT PROVEN** | File does not exist anywhere in the repo (§3); `release/SHA256SUMS.txt` has no `0.2.0-macos` line (§3). |
| 6 | Fresh-unzip `bash release/install_check.sh` passes | **NOT PROVEN** | `release/install_check.sh` exists (1776 B) but no passing macOS run output exists on disk; only the 0.1.1 macOS zip is present (§3). |
| 7 | Honest SUMMARY.md | **NOT PROVEN as verification** | `release/SUMMARY.md` honestly states "Not yet release-tested on a real Mac", and `docs/verification/r044-pending.md` claims no macOS evidence — honest, but honesty does not satisfy the bullet, which requires the Mac-tested app; marked NOT PROVEN. |

## 5. Verdict

VERDICT: R-044 NOT VERIFIED. Next unblocker: get a macOS App run on current
HEAD `6e2d54c` to complete successfully and upload its logs + artifacts,
because runs 48114824578 / 48115974787 remain `queued` and cannot be evidence.
