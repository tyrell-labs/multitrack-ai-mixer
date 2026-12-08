# R044 DECKARD check 316 — `macos-13` hosted-image validity (R-044 only)

Date checked: 2026-12-08 (live web + local repo; read-only, docs only, no runs/downloads).
Scope: `.github/workflows/macos-app.yml` lines 1–45, `research/macos-queue-progress-308.md`,
`.tyrell/CI.md`, and live GitHub sources.

## Current workflow state (local)

- `.github/workflows/macos-app.yml` line 1 title says “built on macos-latest”, but the job's
  `runs-on:` is `macos-13` (approved by queen as arm64 silence-tolerance run; file was not
  edited in this check).
- `.tyrell/CI.md`, checked 2026-12-08T19:17:50+01:00: newest macos-13 run **48128194908**
  (commit ad5c5d4, queued since 18:16Z) was still **queued**; sister run 48128195081 also
  queued. The live run-page re-check this session could not confirm a completed/in-progress
  status — do not treat the queued evidence as completion.
- `research/macos-queue-progress-308.md` (2026-12-08): queued-for-days behaviour attributed to
  queue backlog/surge, not label removal. That read is now out of date on the label question
  (see below).

## Is `macos-13` still a valid hosted image? — No (as of 2026-12-08)

- **macOS 13 deprecation began 2025-09-22; removal set for 2025-12-08** (announcement title
  says 2025-12-04):
  https://github.com/actions/runner-images/issues/13046
- **macOS 14 retirement:** deprecation began 2026-07-06, **GitHub Actions fully retires all
  macOS 14 images on 2026-11-02** (already past):
  https://github.com/actions/runner-images/issues/13518
- **Current hosted-runners reference** (fetched this session) lists only:
  `macos-26`, `macos-26-intel`, `macos-15`, `macos-15-intel`, `macos-latest`, and
  `macos-latest-xlarge` — **no `macos-13` or `macos-14`**:
  https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- **`macos-latest`** is valid but is **arm64** today (stable images are macOS 26 Tahoe as the
  newest; older stable lines retire on GitHub's “latest two stable OS versions” policy):
  https://github.com/actions/runner-images/releases

## Image-by-image (2026-12-08)

| Label | Status |
|---|---|
| `macos-13` | **Removed** — deprecation from 2025-09-22, fully unsupported 2025-12-08 |
| `macos-latest` | Valid, arm64 |
| `macos-14` | **Retired 2026-11-02** (past) — do not migrate to it |
| `macos-15` | Valid (arm64); `macos-15-intel` also listed |
| `macos-26` | Valid (arm64), newest stable image |

## Recommendation

**Switch — do not keep `macos-13`.** It was already removed 2025-12-08; the fact that run
48128194908 was accepted/queued on 2026-12-08 does not prove the label is healthy, and the
queued evidence (`.tyrell/CI.md` §Status + QUEUE308) cannot distinguish “image gone, job
never spawns” from ordinary backlog. Safe targets are `macos-latest` (arm64) or a pinned
`macos-15`/`macos-26` (arm64); note the workflow header already says “built on macos-latest”.
Migration belongs to the queen/builder, not this check (workflow left untouched). If arm64
silence tolerance needs Intel, `macos-15-intel`/`macos-26-intel` are the listed Intel labels.
