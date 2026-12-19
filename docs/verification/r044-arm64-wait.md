# ARM64 macOS App Verification – Wait Report

As of the latest CI information (read from `.tyrell/CI.md` at 2026-12-19T16:30:48+01:00), there is **no completed successful macOS‑app run** for an arm64 build **after** commit `c915f28` (the last known green run at 16:25:27). The current macOS‑app workflow entries are:

| Run ID      | Status      | Commit   | Time (UTC)            | Link |
|-------------|-------------|----------|-----------------------|------|
| 50504943170 | pending     | c63abc5  | 2026-12-19T15:28:01Z  | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504943170 |
| 50504210324 | queued      | 2d81763  | 2026-12-19T15:20:39Z  | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504210324 |
| 50494004267 | completed/failure | 828f53f | 2026-12-19T13:37:32Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50494004267 |

No run after `c915f28` has completed **success** for the macOS‑app workflow, and consequently no arm64 artifact (e.g., `mixer‑0.2.0‑macos‑arm64.zip`) is present in `.tyrell/ci/`. The verification step for requirement R‑044 must therefore wait for a future successful arm64 build.

*This document records the current state and will be updated when a green arm64 run appears.*
