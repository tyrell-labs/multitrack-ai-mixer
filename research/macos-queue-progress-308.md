# macOS runner queue — QUEUE308 progress check (R-044, docs/live-evidence only)

Date: 2026-12-08. Scope: read-only web/docs check, no code changes, no test downloads.
Task: what changed since wake 304 (`research/macos-runner-queue304.md`), based on live
GitHub Actions run pages, githubstatus.com and official GitHub Docs fetched today.

## Access notes / fetch failures (honest record)

- GitHub REST API (`api.github.com/repos/tyrell-labs/multitrack-ai-mixer/actions/runs/<id>`)
  returned **HTTP 403 "rate limit exceeded"** for all three run ids — no API JSON
  (job names/step lists/artifacts/created-updated timestamps) could be retrieved this wake.
  Evidence below therefore comes from the public run **web pages**
  (`github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/<id>`) plus local `.tyrell/CI.md`
  and the 304 note it follows.
- Short URL `github.com/actions/runs/<id>` returned **404** (not evidence; correct repo-scoped
  path works).
- Some doc URLs 404'd (`docs.github.com/en/actions/concepts/runners/github-hosted-runners`,
  `.../concepts/workflows-and-actions/usage-limits-billing-and-administration`,
  `.../reference/workflows-and-actions/usage-limits-billing-and-administration`).
  Current valid paths that **did** fetch (see Sources) are the runners reference and the
  workflow-runs REST reference.

## (1) Live run status — 48124841869 / 48122302496 / 48121800767

Excerpted from the run web pages fetched 2026-12-08 (UI also notes "Uh oh! There was an
error while loading" — annotations/artifacts still rendered; logs require sign-in so per-step
lists were not visible via this route).

| Run | Workflow / commit | Live page shows | Reading |
|---|---|---|---|
| 48121800767 | macOS app (`macos-app.yml`), a0d1c4e, triggered 2026-12-08 17:44Z | **Status Failure, total duration 15m 2s**, job `macos-app` (15m 2s), artifacts "–" (none). Annotations: "The job was not acquired by Runner of type hosted even after multiple attempts" + "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times." | **A runner did NOT pick this up.** No steps executed; the job sat in queue and GitHub marked it failed after ~15 min because no hosted runner was acquired. This is a capacity timeout, not a build/test failure and not a code/cancel issue in our YAML. |
| 48124841869 | Package (`package.yml`), 2ee3fbc, triggered 2026-12-08 17:59Z | **Status Queued**, "Matrix: package 2/3 jobs completed"; ubuntu-latest and windows-latest jobs completed (artifacts `mixer-ubuntu-latest-py3.11-bundle` 188 KB, `mixer-windows-latest-py3.11-bundle` 189 KB); the macOS matrix leg still waiting. | Non-macOS legs ran fine — the backlog is specific to the **macOS pool**, not repo-wide or workflow-wide. |
| 48122302496 | macOS app (fb62f97, R-044 SIGTERM fix) | **Status Queued** (page loads, no completed duration/artifacts). | Still waiting for a macOS hosted runner; consistent with the capacity annotation on 48121800767. |

Worked **around** the API rate limit only for status/conclusion-level facts; step counts,
job-level timestamps and artifact digests beyond the two completed Package bundles could
not be confirmed this wake (API 403).

## (2) githubstatus.com — any Actions/macOS incident today (2026-12-08)?

Fetched `https://githubstatus.com/` (and `www.githubstatus.com/`):

- **"All Systems Operational"**, Actions component listed Operational.
- Past-incidents list: **"Dec 8, 2026 — No incidents reported today."**
- The only recent entry is **Dec 7, 2026 "Disruption with GitHub Actions"** (investigating
  19:32 UTC, mitigation/monitoring through ~19:56–20:09 UTC, then Resolved). Its Dec 7
  wording — "Users may experience failures or delays when queueing and running workflows…
  delays while we work through the remaining backlog" — matches the failure mode we see,
  but it predates today's runs and is marked resolved.

So: **no declared incident/capacity notice for 2026-12-08.** The platform considers
Actions healthy; the macOS-specific queueing is happening **below** incident threshold as a
standing capacity constraint (it surfaces only as per-run annotations, per (1)).

## (3) Official-docs re-confirmation: what plausibly explains growing queue latency

From `https://docs.github.com/en/actions/reference/runners/github-hosted-runners`
(fetched successfully):

- macOS arm64 standard runners (`macos-latest`, `macos-15`, `macos-26`, `xcode-27` — 3 CPU /
  7 GB, M1) are a **small, separate pool** with their own specs, distinct from the
  Linux/Windows pools — consistent with Package's Ubuntu/Windows legs completing while the
  macOS leg waits.
- Docs state verbatim: **"During periods of high demand, jobs that run on macOS runners may
  take longer to start. GitHub monitors macOS usage and plans capacity to meet demand over
  time."** I.e. queue latency on macOS is an acknowledged, expected-under-load behaviour,
  sized by GitHub's capacity planning, not by repo config.
- Larger runners (more capacity) are an org/enterprise-plan feature — not a lever a repo
  (or a free/public repo) can pull to relieve queueing; nothing in the workflow YAML
  (labels, needs, timeouts) changes hosted-pool availability. The macOS job timeout has
  also not been touched (per 304).

**Re-confirmed conclusion:** growing/standing macOS queue latency is plausibly and most
simply explained by **hosted macOS arm64 pool capacity / regional backlog** (GitHub-side),
aggravated the day after the Dec 7 Actions disruption/backlog. Repo-side config
(workflow YAML, labels, retries) has no fix for "no runner acquired"; the only observed
outcome is GitHub failing the job after ~15 min when the queue exceeds its patience
(48121800767). If capacity is the cause, there is **no repo-side fix** — wait/retry,
or move the signal off macOS runners.

## What changed since wake 304

- 304: both macOS runs (48121800767, 48122302496) were `queued` with no outcome; sibling
  Package runs also queued.
- 308 (live pages): 48121800767 **flipped queued → completed/failure** and the failure
  reason is now explicit — **"job was not acquired by Runner of type hosted even after
  multiple attempts"** with a platform capacity annotation, 15m 2s, zero artifacts. This
  confirms a runner never executed it (0 steps), rather than a cancelled/short-circuited run.
- 48124841869 (newer, 17:59Z) and 48122302496 **still queued**; 48124841869's non-macOS
  legs completed, isolating the backlog to macOS runners.
- Status page: no Dec 8 incident; Dec 7 disruption resolved (but its backlog window and
  the docs' high-demand warning keep capacity the best-supported explanation).

## Verdict

The queue has not cleared. The one run that resolved did so by **capacity timeout
(failure without execution)**, not by finally getting a runner. Evidence supports a
GitHub-side macOS arm64 hosted-runner capacity constraint with no declared incident and
no repo-side remedy. Practically: macOS CI signal remains unreliable until GitHub's
macOS pool drains; urgent signal should not depend on `macos-latest`.

## Evidence still needed for R-044 (a future wake)

1. Authenticated API reads (to beat the 403): `GET .../actions/runs/<id>`,
   `GET .../actions/runs/<id>/jobs` (per-job `started_at`/`completed_at`, step names/counts —
   to prove 0 executed steps on 48121800767 and whether 48124841869/48122302496's macOS legs
   ever start), `GET .../actions/runs/<id>/artifacts`.
2. Whether 48124841869/48122302496 eventually run, fail the same ~15 min way, or get
   cancelled — distinguishes "slow pool" from "pool effectively unavailable".
3. A newer githubstatus.com check on the day the outcome changes (watch for a macOS/Actions
   capacity notice if the backlog worsens).
4. Only then: a builder decision — e.g. gate/relax macOS requirement, move fast signal to
   Ubuntu, or accept macOS best-effort — which is outside this read-only scope.

## Sources (all actually fetched 2026-12-08)

- https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48121800767
- https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48124841869
- https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48122302496
- https://githubstatus.com/ and https://www.githubstatus.com/ (Dec 8: no incidents;
  Dec 7 Actions disruption, resolved)
- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
  ("During periods of high demand, jobs that run on macOS runners may take longer to start…")
- https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run (valid path;
  API itself 403 rate-limited this wake)
- Prior wake: `research/macos-runner-queue304.md`; local `.tyrell/CI.md` (checked
  2026-12-08T19:07:11+01:00); `research/macos-runner-queue304.md` referenced below.
