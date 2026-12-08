# macOS runner queue — QUEUE304 research (read-only)

Date: 2026-12-08 (approx). Scope: metadata/docs only, no test downloads. Methods: read
`.github/workflows/macos-app.yml`, `.github/workflows/package.yml` (labels only), prior
`docs/ci-status*.md` snapshots for run-id context; `fetch_url` on GitHub public docs,
`actions/runner-images`, and `githubstatus.com`. No workflows/code/evidence edited.

## (a) Repo label

- `.github/workflows/macos-app.yml`: `runs-on: macos-latest` (single job, R-044). Read in full.
- This is a floating alias, not a pinned image. Per GitHub docs it currently resolves to the
  newest stable macOS arm64 image in the same pool as `macos-15`, `macos-26`, `xcode-27`
  (3-vCPU M1, 7 GB RAM, arm64 — same spec for all four labels). Intel is a different pool:
  `macos-15-intel` / `macos-26-intel` (4-vCPU Intel).
  Source: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- `actions/runner-images` README (fetched): available images include `macos-15`, `macos-15-intel`,
  `macos-26`, `macos-26-intel`, `macos-26-xcode-26.4`; `macos-14`/`macos-14-xcode` are listed as
  **deprecated, no longer available**. So pinning to `macos-14` is not a viable escape hatch.
  Source: https://github.com/actions/runner-images

## (b) What GitHub docs say

1. **Private-repo macOS runners are not free/unlimited.** For private repositories, standard
   GitHub-hosted runners "draw from your GitHub account's included compute usage, and are then
   charged at the per-minute rates" (Actions runner pricing; macOS is the most expensive standard
   tier, 10x the Linux base rate). Public repos: free and unlimited.
   Sources: https://docs.github.com/en/actions/reference/runners/github-hosted-runners and
   https://docs.github.com/en/billing/reference/actions-minute-multipliers
2. **Billing model.** A plan includes a monthly included compute amount; usage is charged to the
   repository owner; after the included amount is consumed, additional usage is billed.
   Sources: https://docs.github.com/en/billing/concepts/product-billing/github-actions and
   https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions
   - Honest gap: the specific "spending limit / $0 limit pauses workflows" docs pages returned
     HTTP 404 via fetch_url on the URLs tried (multiple path variants), so I could **not** cite
     the exact $0-spending-limit wording from the docs in this session. The billing pages above
     confirm included-vs-billed behaviour but not the $0-limit pause rule verbatim.
3. **macOS start delays are documented.** Same runners reference: "During periods of high demand,
   jobs that run on macOS runners may take longer to start. GitHub monitors macOS usage and
   plans capacity to meet demand over time." Concurrency is plan-limited.
   Source: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
4. **Live incident evidence (fetched githubstatus.com, 2026-12-08).** Dec 7, 2026:
   "Disruption with GitHub Actions" — 19:29Z investigating reports of degraded Actions
   availability; 19:33Z "Users may experience failures or delays when queueing and running
   workflows"; 19:56Z mitigations applied, "Users may still see delays while we work through
   the remaining backlog"; 20:09Z mitigated/returned to normal, monitoring; later resolved.
   Dec 8: "No incidents reported today"; status page shows Actions Operational.
   Source: https://githubstatus.com/

## (c) Fit to the symptom (queued since 17:09Z, siblings completed/failed)

- The queued runs are all `macos-app` on `macos-latest`; sibling Linux/Windows work in other
  workflows completed or failed (i.e. it ran and produced a result), which argues **against** a
  hard account-wide billing/spending-limit block — that would be expected to stop private-repo
  jobs across runner types, not selectively strand only macOS jobs while other jobs execute.
- It **matches** the documented macOS-pool behaviour plus the Dec 7 incident: macOS capacity is
  the tightest standard pool, start delays under high demand are expected, and the incident
  explicitly caused queueing delays/backlog in Actions that evening. Runs queued from 17:09Z
  on Dec 7 would have been caught in/around that backlog window (incident declared 19:29Z,
  backlog still clearing at 19:56Z). Exact per-run timestamps (17:09Z vs 19:29Z start) mean the
  incident alone does not fully explain a queue beginning ~2h earlier; a pre-existing macOS
  pool backlog / high-demand variance is consistent with the docs note, but not proven.

## Verdict

1. **Most likely cause:** transient macOS runner-pool capacity/backlog (documented high-demand
   delays), compounded by the Dec 7 GitHub Actions disruption/backlog — not a repo
   misconfiguration and, on current evidence, not a billing/quota block. Confidence: moderate;
   billing cannot be ruled out from docs alone (see gap in (b)(2)), but sibling runs executing
   makes a pure $0-spending-limit block unlikely.
2. **Repo-side fix?** No meaningful one. Changing `macos-latest` → `macos-15`/`macos-26` only
   renames within the same arm64 pool (same spec), so it would not add capacity; `macos-14` is
   deprecated/unavailable; switching to Intel (`macos-15-intel`) changes architecture and specs
   and is not a drop-in fix. If billing/quota were the cause, the fix is account-side only
   (raise spending limit / check included compute in org/user billing settings) — a user/admin
   action, not a workflow edit. No workflow change is recommended on this evidence.
3. **Evidence that would confirm it:**
   - Re-check the run list now: if the queued runs have since started/completed/cancelled and
     Actions is Operational, that confirms transient backlog (githubstatus already shows Dec 8
     no incidents, Actions Operational).
   - Billing/settings check by a repo owner: Actions usage vs included compute and spending
     limit — if usage is under the limit and macOS jobs run, billing is excluded.
   - A fresh `workflow_dispatch` of `macos-app` (smallest possible trigger): if it starts
     promptly now, pool capacity has recovered; if it queues again while a Linux job runs,
     macOS-pool-specific backlog persists.
   - REST API run/job data (`conclusion`, `created_at`/`started_at` lag) via
     https://docs.github.com/en/rest/actions/workflow-runs to quantify queue duration per pool.

## Limitations / not done

- No live GitHub API query of runs 48121800767/48120475589 in this session; run status beyond
  the task statement and prior `docs/ci-status*.md` snapshots was not re-verified.
- Spending-limit ($0) docs pages 404'd via fetch_url; that specific rule is uncited (see (b)(2)).
- No workflow, code, or evidence doc was edited, per instructions.
