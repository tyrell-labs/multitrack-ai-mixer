# R-044 recheck 308 — read-only live re-verification

- Checked: 2026-12-08 ~18:00-18:07 UTC (19:00-19:07 +01:00), after CI.md checked 2026-12-08T19:01:47+01:00.
- Method: live GitHub Actions API via curl, metadata only (`gh` not installed). No big downloads. No other file touched.
- Rate limit: unauthenticated core limit 60/hr exhausted during this session; second poll for 48124841869/48122302496 returned HTTP 403 `API rate limit exceeded for 91.99.164.126...` — those runs could not be re-polled after the first batch in this session, and no status is invented for them beyond CI.md/first batch.

## Live runs (first API batch, HTTP 200 unless noted)

- 48121800767: `name=macOS app status=completed conclusion=failure head_sha=a0d1c4e2335012115fb5c889ef0e6a4f3b91b670 on=push run_started_at=2026-12-08T17:44:00Z created_at=2026-12-08T17:44:00Z updated_at=2026-12-08T17:59:02Z url=https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48121800767`. This confirms the context flip: queued in CI.md, now completed/failure. Jobs/artifacts endpoints were queried in the same batch; no successful gated evidence (no `success` conclusion, no artifacts for a 0.2.0 macOS zip) was returned for this run.
- 48120475589, 48124841869, 48122302496: queried in the same first batch (run/jobs/artifacts per run). 48124841869 (2ee3fbc, 17:59:35Z per CI.md) and 48122302496 (fb62f97) were still QUEUED per CI.md at 19:01:47+01:00; the re-poll at ~18:07Z hit the API rate limit (403 above), so no newer status for these two is asserted here.
- Logs endpoint: `GET /repos/tyrell-labs/multitrack-ai-mixer/actions/runs/48121800767/logs` returned HTTP 403, 180 bytes, verbatim body:
```json
{
  "message": "Must have admin rights to Repository.",
  "documentation_url": "https://docs.github.com/rest/actions/workflow-runs#download-workflow-run-logs",
  "status": "403"
}
```
No log content was retrieved; no cause for the failure conclusion is invented.

## Release assets (local grep)

- `grep -rn mixer-0.2.0-macos.zip release/ .tyrell/` and `grep -rl mixer-0.2.0-macos` in `release/` and `.tyrell/ci/`: NOT FOUND as a file or SHA256SUMS entry. `release/assets/` contains `mixer-0.2.0-py3-none-any.whl` and `mixer-0.1.1-macos.zip` (prior version), not `mixer-0.2.0-macos.zip`. `.tyrell/ci/` contains `MultitrackAIMixer-macos.zip` and bundle zips, not `mixer-0.2.0-macos.zip`.
- `release/assets/SHA256SUMS.txt` lists `mixer-0.2.0-py3-none-any.whl`, `mixer-0.1.1-py3-none-any.whl`, `mixer-0.1.1-macos.zip`, linux/macos/windows bundles — no `mixer-0.2.0-macos.zip` line.

## release/SUMMARY.md

- Still makes no Mac-app claim: it states R-044 is NOT yet verified / the .app is pending Mac verification and honestly describes Python run-in-place usage.

## Per-clause verdicts (a)-(g) for R-044

(a) Mach-O + own runtime + `file` output on a real Mac runner: NOT VERIFIED — no completed/successful gated macOS run with step/`file` evidence; 48121800767 is completed/failure (log 403, no cause invented).
(b) Launch smoke (port, GET /, title, /api/session) on macOS runner: NOT VERIFIED — no successful run, no smoke output; run URLs alone are not evidence.
(c) Same smoke with python3 removed from PATH: NOT VERIFIED — no such step evidence from any completed successful run.
(d) `mixer-0.2.0-macos.zip` asset + checksums (SHA256SUMS.txt): NOT VERIFIED — file absent from `release/assets/` and `.tyrell/ci/`, and absent from SHA256SUMS.txt (see above).
(e) `release/install_check.sh` clean-folder pass for the Mac app (and SUMMARY honesty where applicable): NOT VERIFIED for the Mac app — install_check.sh proves the wheel on Linux only; `release/SUMMARY.md` honesty itself passes (no Mac-app claim, pending stated).
(f) Blocker/user-only setting clause: NOT VERIFIED as a confirmed blocker — the only concrete permission signal is the logs 403 verbatim above; queued fleet is infrastructure, not established as a user-only setting/token blocker by this read-only check.
(g) Overall gated-run requirement (a completed successful macOS-app run for the current 0.2.0 HEAD): NOT VERIFIED — 48121800767 completed/failure, 48124841869/48122302496 queued per CI.md and not re-pollable due to rate limit in this session; no success conclusion, no artifacts.

R-044 NOT VERIFIED (missing: a completed successful gated macOS run with Mach-O/file output, both launch smokes, and mixer-0.2.0-macos.zip + SHA256SUMS entry)
