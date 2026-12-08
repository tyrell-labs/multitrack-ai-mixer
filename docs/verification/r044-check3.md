# R-044 check3 — read-only evaluation (tiny scale, no builds/downloads/app run)

**Verdict: NOT VERIFIED — blocked-on-CI.** The newest macOS App runs are still
`queued` and have never started, so they have produced no logs, no `file`
output, and no artifacts. No R-044 `done when` bullet is proven. No result
from a queued run is claimed anywhere below.

Method: read-only inspection only (no builds, no downloads, no run of the
app, no edits to any other file). Evidence for every claim is a run id/link
from `.tyrell/CI.md` or an explicit on-disk path + size.

## 1. CI status

- Requested path `/workspace/.tyrell/CI.md` does not exist on this box. The
  CI file actually read is `/work/.tyrell/CI.md` (`.tyrell/CI.md` in the repo),
  whose header says: **checked 2026-12-08T18:18:56+01:00** (`.tyrell/CI.md:1`).
- Newest GitHub Actions runs, verbatim from `.tyrell/CI.md` (newest first):

| Run id | Status/result | Workflow | Commit | Time (UTC) | Link |
|---|---|---|---|---|---|
| 48115975029 | queued/- | Package | fc74a94 | 2026-12-08T17:15:03Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48115975029 |
| **48115974787** | **queued/-** | **macOS app** | fc74a94 | 2026-12-08T17:15:03Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48115974787 |
| **48114824578** | **queued/-** | **macOS app** | 846f78f | 2026-12-08T17:09:28Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48114824578 |
| 48114824576 | queued/- | Package | 846f78f | 2026-12-08T17:09:28Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48114824576 |
| 48112617281 | completed/failure | macOS app | ea8d8ef | 2026-12-08T16:58:50Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48112617281 |
| 48112617210 | completed/failure | Package | ea8d8ef | 2026-12-08T16:58:50Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48112617210 |

- Focus run **48114824578** (commit `846f78f`, 2026-12-08T17:09:28Z): `queued/-`
  per `.tyrell/CI.md` — i.e. never started; it has produced zero steps, zero
  logs, zero artifacts. Its successor **48115974787** (commit `fc74a94`,
  2026-12-08T17:15:03Z) is likewise `queued/-`. The only completed macOS App
  run in the list, 48112617281 (`completed/failure`, commit `ea8d8ef`),
  predates the launch-smoke workflow and cannot prove the current bullets.
  HEAD at inspection: `8bbd09a` (`git log --oneline -5`), later than both
  queued commits.

## 2. What actually exists on disk

### `.tyrell/ci/` (`ls -l`, bytes; `du -b` agrees)

| File | Size (bytes) |
|---|---|
| `MultitrackAIMixer-macos.zip` | 94989 |
| `mixer-0.1.1-py3-none-any.whl` | 94619 |
| `mixer-0.1.1-py3-none-any.whl.sha256` | 95 |
| `mixer-linux-py3.11.18-bundle.zip` | 93137 |
| `mixer-linux-py3.11.18-bundle.zip.sha256` | 99 |
| `mixer-macos-py3.11.9-bundle.zip` | 93139 |
| `mixer-macos-py3.11.9-bundle.zip.sha256` | 98 |
| `mixer-windows-py3.11.9-bundle.zip` | 93787 |
| `mixer-windows-py3.11.9-bundle.zip.sha256` | 101 |

- `.tyrell/ci/MultitrackAIMixer-macos.zip` (94989 B) is the pre-0.2.0
  **bash-launcher** bundle, not a Mach-O app: its
  `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer` entry is **573
  bytes** and begins `#!/usr/bin/env bash\n# Multitra…` (read directly from
  the zip); the payload README inside says `MultitrackAIMixer 0.1.1`.
  It must not be cited as Mach-O evidence.
- **No `mixer-0.2.0-macos.zip` exists anywhere**: `find . -name
  "mixer-0.2.0-macos.zip"` returns nothing, and `ls
  .tyrell/ci/*0.2.0* release/assets/mixer-0.2.0*` shows only the 0.2.0 wheel
  (below). No `.log`, smoke log, or Mach-O log file exists in the repo
  (`find` for `*.log`/`*smoke*`/`*mach*` is empty), and the string `Mach-O`
  occurs only in workflow comments / docs / outbox notes — never as captured
  `file` output.

### `release/assets/` (`ls -l`, bytes)

| File | Size (bytes) |
|---|---|
| `SHA256SUMS.txt` | 575 |
| `mixer-0.1.1-macos.zip` | 94964 |
| `mixer-0.1.1-macos.zip.sha256` | 88 |
| `mixer-0.1.1-py3-none-any.whl` | 94591 |
| `mixer-0.1.1-py3-none-any.whl.sha256` | 95 |
| `mixer-0.2.0-py3-none-any.whl` | 96807 |
| `mixer-0.2.0-py3-none-any.whl.sha256` | 95 |
| `mixer-linux-py3.11.18-bundle.zip` / `.sha256` | 93111 / 99 |
| `mixer-macos-py3.11.9-bundle.zip` / `.sha256` | 93113 / 98 |
| `mixer-windows-py3.11.9-bundle.zip` / `.sha256` | 93759 / 101 |

- `release/assets/SHA256SUMS.txt` (575 B) lists only `mixer-0.2.0-py3-none-any.whl`,
  `mixer-0.1.1-py3-none-any.whl`, `mixer-0.1.1-macos.zip` — **no
  `mixer-0.2.0-macos.zip` line and no sidecar for it**.
- `release/SUMMARY.md` (line 3) is honest and consistent with this state:
  "R-044 (a real macOS app) is NOT yet verified — no macOS CI evidence has
  been captured … pending Mac verification, not a verified macOS app."
- `docs/verification/r044-pending.md` (title line) states "Status: **PENDING —
  no macOS evidence claimed in this change**" and records the queued-CI
  blocker with run links. Both files agree with the disk state above.

## 3. Is `.github/workflows/macos-app.yml` capable of producing each bullet?

Judged on capability only (what the workflow *would* emit if it ran), not on
any output — it has not run to completion.

| R-044 bullet | Capable? | Where in `.github/workflows/macos-app.yml` |
|---|---|---|
| `file` Mach-O check | **Yes** | Step "Verify the Mac binary is a real Mach-O…" (`file` on `Contents/MacOS/MultitrackAIMixer`, grep for Mach-O, loud failure otherwise); plus the earlier fallback-grep that fails the job if `make_app.py` falls back to system python3/bash. |
| Bundle size (tens of MB expected) | **Yes, as evidence** | `du -sh …/MultitrackAIMixer.app \| tee -a size.log`. Note: it records the size but asserts no minimum threshold — it can *produce* the size, it cannot *enforce* tens of MB. |
| Launch smoke: `/` 200 + title + `/api/session` | **Yes** | `smoke()` helper: launches `--headless --port 8765 --ready-file`, polls ≤30 s, asserts `GET /` → 200, `<title>Multitrack AI Mixer</title>`, `GET /api/session` → 200 JSON, SIGTERM → exit 0, saves log. |
| Same smoke with `python3` removed from PATH | **Yes** | Second call: `PATH=/usr/bin:/bin`, asserts `command -v python3` fails first, same 200/title/`/api/session` checks, with the comment explaining PyInstaller bundles the interpreter. |
| Zip named `mixer-<version>-macos.zip` + checksums | **Yes** | `make_app.py --version 0.2.0` → `test -f mixer-0.2.0-macos.zip`, `shasum -a 256` + `.sha256` sidecar, `actions/upload-artifact` of the zip + `size.log`/`make_app.log`. |
| `install_check` | **No — gap** | `grep install_check .github/workflows/macos-app.yml` (and `package.yml`) returns **no matches**. `release/install_check.sh` takes a *wheel* path (its header: `install_check.sh path/to/wheel`), so this workflow produces no `install_check` evidence for the macOS zip. That bullet needs a separate step/run; the workflow alone cannot close it. |

## 4. Strict per-bullet verdicts for R-044

| Bullet (REQUIREMENTS.md R-044 "done when") | Verdict | Evidence / why |
|---|---|---|
| `file` on `Contents/MacOS` executable is a Mach-O binary, app contains its own Python runtime, `file` output + bundle size shown | **blocked-on-CI (not proven)** | Runs 48114824578 / 48115974787 both `queued/-` (`.tyrell/CI.md`, links in §1) — no `file` output exists. Only zip on disk, `.tyrell/ci/MultitrackAIMixer-macos.zip` (94989 B), contains a 573 B `#!/usr/bin/env bash` script, not Mach-O (§2). |
| CI launch smoke evidence with run URL + log excerpt (`/` 200, title, `/api/session`, exit code) | **blocked-on-CI (not proven)** | No smoke log on disk; queued runs have no logs (§1, §2). Workflow is capable (§3) but has not executed. |
| No-system-python3 smoke (same checks, `python3` off PATH) | **blocked-on-CI (not proven)** | Same: no log, queued runs only (§1). Workflow is capable (§3). |
| Release asset `mixer-<version>-macos.zip` + checksums + install_check | **not proven (and install_check not produced by this workflow)** | `mixer-0.2.0-macos.zip` absent everywhere on disk; `release/assets/SHA256SUMS.txt` has no line for it (§2). `install_check` is absent from `macos-app.yml` and targets the wheel (§3). |
| `release/SUMMARY.md` wording (Mac app not yet verified) | **proven (honest)** | `release/SUMMARY.md:3` explicitly says NOT yet verified / pending Mac verification (§2); `docs/verification/r044-pending.md` says PENDING (§2). |

**Overall: R-044 NOT VERIFIED.** Nothing here is a product failure — it is
purely blocked on macOS CI: runs 48114824578 and its successor 48115974787
remain `queued` with zero evidence produced.

Next step to close: wait for (or re-trigger) a `macOS app` run on a commit
containing the current workflow and confirm `completed/success` + its
artifacts, then re-check: (1) `file` Mach-O + `du` size from the run log,
(2) both smoke logs (200 / title / `/api/session` / exit 0, and the
no-python3 variant), (3) `mixer-0.2.0-macos.zip` + `.sha256` present, and
(4) add/run an `install_check` step — it is not in `macos-app.yml` today.
