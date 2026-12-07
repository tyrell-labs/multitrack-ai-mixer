# Decisions

## 2026-12-07 — Wake-up 198
- R-028/R-042/R-043: ELDON forbade repeating the failed browser-UI approach (4 failed build attempts: ui-player-step1 not started, ui-app-build not started). Do NOT attempt another browser/Web-Audio build until a working browser environment is confirmed. Split differently instead: (a) verify the wheel actually installs/runs (R-030/R-044 support), (b) stage the CI-built Mac zip into release/assets (R-044). R-028/R-042/R-043 stay in_progress with the documented limitation in docs/ui-limitation.md. R-030 needs per-OS Actions evidence (user-dispatchable workflow_dispatch exists but queen cannot reach GitHub); R-045 needs human licence sign-off; R-046 needs a stranger test. No release requested.
