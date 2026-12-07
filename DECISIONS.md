# Decisions

## 2026-12-07 — Wake-up 198
- R-028/R-042/R-043: ELDON forbade repeating the failed browser-UI approach (4 failed build attempts: ui-player-step1 not started, ui-app-build not started). Do NOT attempt another browser/Web-Audio build until a working browser environment is confirmed. Split differently instead: (a) verify the wheel actually installs/runs (R-030/R-044 support), (b) stage the CI-built Mac zip into release/assets (R-044). R-028/R-042/R-043 stay in_progress with the documented limitation in docs/ui-limitation.md. R-030 needs per-OS Actions evidence (user-dispatchable workflow_dispatch exists but queen cannot reach GitHub); R-045 needs human licence sign-off; R-046 needs a stranger test. No release requested.

## 2026-12-07 — Wake-up 200 (user decision)
- User said "Yes, agents sign": human_signoff is REPLACED by a two-agent sign-off for R-045. First agent (licence-first) opens the licence page of the exact file (evidence_url) and records verbatim licence text, URL, date and recomputed SHA-256. Second, different agent (licence-second) re-opens the page, re-computes the checksum, and records `agent_signoff` {agent, date, decision, what_checked}. The two agent identities must differ (gate enforces this).
- Licence policy narrows to CC0, public-domain and CC BY only (CC-BY-3.0/4.0, CC0-1.0, plus an explicit public-domain entry if needed). Any other licence_id must still fail the gate.
- `tools/manifest_gate.py` + its tests + docs are updated so the gate passes only with a valid `agent_signoff` and fails without it. All evidence (verbatim texts, fetched URLs, dates, checksums, both sign-offs) is kept under `docs/real-music/` for user audit. Reversible: revert this entry and the gate change to restore the human-sign-off policy.
