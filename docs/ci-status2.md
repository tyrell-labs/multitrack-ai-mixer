# CI status2 — R-030 / R-044 re-check (research only)

Date: 2026-12-07 (approx, time-pressed). Author: CI-RECHECK.
Method: read BRIEF.md, PLAN.md, `.github/workflows/package.yml`, `.github/workflows/macos-app.yml`, `formula/mixer.rb`, `release/SUMMARY.md`, `release/assets/`; live GitHub API via `fetch_url` (succeeded — returned JSON for workflows/runs/commits/artifacts/jobs/releases/tags; HTML run pages returned generic chrome/404). `.tyrell/CI.md` and `.tyrell/ci/` were **not present** in this checkout (`list_files .tyrell` empty, `read_file .tyrell/CI.md` → FileNotFound), so local CI snapshot/artifacts could **not** be re-verified here. No CI triggered, no code/workflow/test run. Commit pending (no shell/git tool available in this run; file written as `docs/ci-status2.md` only).

## (1) Newest Package / macos-app runs (GitHub API, live)

| Workflow | Run id | Status/conclusion | Head SHA | Started (UTC) | URL |
|---|---|---|---|---|---|
| Package | 47940762040 (#210) | queued / null | 3c664976ac058c44e1260b563aaf1d1df314698e | 2026-12-07T23:05:02Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47940762040 |
| macos-app | 47940762147 (#77) | queued / null | 3c664976ac058c44e1260b563aaf1d1df314698e | 2026-12-07T23:05:02Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47940762147 |

Newer than the prior snapshot in `docs/ci-status.md` (Package 47938902268 / macos-app 47938902254, `queued`, commit `0cc52c5`, 2026-12-07T22:54:02Z). Package run jobs: 3 jobs listed (IDs 147053364518 etc., `queued`); macos-app jobs: 1 job (147053363966, `queued`). **Verdict: (1) CONFIRMED newest runs exist, both still `queued`, no result yet — not green, not red.**

## (2) Any run on commit `adf7f5a` or later?

- `GET /actions/runs?head_sha=adf7f5a32a71354cf4859f7bb21a495768d92099` → `total_count: 0` — **no run exactly on `adf7f5a`**.
- Commit `adf7f5a` exists (author Tyrell, 2026-12-07T23:04:48Z; head of newest runs `3c66497` is dated 23:04:56Z, 8 s later, "Requirements: R-046 done, R-042 done, R-043 done").
- `GET /actions/runs?head_sha=3c664976…` → 2 runs (the pair above), both `queued`.
**Verdict: (2) NO run on `adf7f5a` itself; YES runs on the later HEAD `3c66497`, but queued — no completed result at/after `adf7f5a`.**

## (3) New `*-macos*.zip` / checksum sidecars since `cebd280` green run?

Baseline `cebd280` green runs were Package 47796727423 / macos-app 47796727593 (per prior docs).

- GitHub artifacts: Package 47940762040 → 2 artifacts (`mixer-windows-latest-py3.11-bundle`, 187,825 bytes, + one further bundle; no `*-macos*.zip` seen in returned list). macos-app 47940762147 → `total_count: 0` artifacts.
- Both newest runs are `queued`, so they have produced no downloadable artifact yet.
- Local `release/assets/`: `mixer-0.1.1-macos.zip` (91,455 bytes) + `SHA256SUMS.txt` + wheel still present — these are the staged copies from the old green run (per `docs/macos-zip-staging.md`), **not** evidence of a new run.
- `.tyrell/ci/`: not in checkout — could not list; **no local verification possible**.
- Release v0.1.1: API `releases/tags/v0.1.1` returned asset metadata (truncated); `.../assets?per_page=100` → 404. No new macOS asset could be positively confirmed from the returned data.
**Verdict: (3) NO new `*-macos*.zip` artifact or checksum sidecar confirmed since `cebd280`; `.tyrell/ci/` unverifiable in this checkout; queued runs have not emitted artifacts.**

## (4) Homebrew formula real URL+sha256? Placeholder wording left? — FIXED 2026-12-08 (see §5 addendum)

`formula/mixer.rb`: real URL `https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl`, sha256 `45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055`, version 0.1.1 — matches local wheel; no TODO/placeholder tokens found in the formula.
Wording at the time of that check (now superseded, see §5): placeholder wording **remained** in the `package.yml` header and in `release/SUMMARY.md`. Both have since been reworded in-repo to state the real URL+sha256 for v0.1.1. The published GitHub `v0.1.1` release-page text and the v0.1.1 tag snapshots still contain the old sentence and were deliberately left (published/tagged history cannot be edited from the repo)  (as recorded in `docs/ci-status.md` §b; live release-page HTML fetch only returned generic chrome — “Assets 6 — Loading / error” — so live asset resolution remains unproven; repo is public per API (`private:false`) but unauthenticated download was not attempted).
**Verdict: (4) FORMULA REAL in-file (URL+sha256 stamped); at that check YES placeholder wording still remained in `package.yml` header and release notes — since fixed in-repo (see §5); live public install unverified; tagged v0.1.1 snapshots/published page deliberately retain old wording.**

## Bottom line

Newest CI (47940762040 / 47940762147 on `3c66497`) is **queued, not green**; no run on `adf7f5a`; no new macOS zip/sidecar confirmed; formula is stamped (placeholder wording in workflow/release notes since fixed in-repo, see §5). **R-030/R-044 still NOT verified — re-check after queued runs complete.** `fetch_url` **could** reach the GitHub API in this run (HTML run pages alone would not suffice).
## (5) Addendum 2026-12-08 — CI-wording fix (R-030/R-044)

Editor: CI-WORDING-FIX. Re-read `.tyrell/CI.md` (file mtime 2026-12-07T23:13:19Z; checked 2026-12-08T00:13:19+01:00) against this status.

- Latest **Package** run: **47940762040**, queued / `-`, on `3c66497`, 2026-12-07T23:05:02Z (https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47940762040). Latest completed Package: **47938360431**, success, on `c6c51b1`, 2026-12-07T22:50:21Z; before that **47937989164** success on `053db72`.
- Latest **macos-app (Mac app)** run: **47940762147**, queued / `-`, on `3c66497`, 2026-12-07T23:05:05Z (https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47940762147). No completed/success macos-app run appears in the checked list (prior entries are error/in-progress).
- Runs on `adf7f5a` (2026-12-07T23:04:25Z) or `e07945f` (2026-12-07T23:08:56Z): **none** in `.tyrell/CI.md` (0 matches for either SHA). Both commits postdate/around the `3c66497` queued pair and have no CI run recorded at re-read time.
- New `*-macos*.zip` / checksum artifacts: **no new MultitrackAIMixer-macos.zip** (app zip; `release/assets/MultitrackAIMixer-macos.zip` still 2026-12-07T21:09:20Z). `.tyrell/ci/` gained only the Package bundle `mixer-macos-py3.11.9-bundle.zip` + `.sha256` (2026-12-07T23:13:27Z, from Package success 47938360431) — a wheel bundle, not the macOS app zip. No new app checksum sidecar.
- Wording fixed in this change (wording only; no URL, checksum, version or workflow logic touched): `.github/workflows/package.yml` header now states the formula has a real URL+sha256 for v0.1.1; `release/SUMMARY.md` Limits sentence likewise. `formula/mixer.rb` itself was **not edited** (real URL `…/v0.1.1/mixer-0.1.1-py3-none-any.whl`, sha256 `45559ffe…3055` unchanged).
- Deliberately left: v0.1.1 tag snapshots (`git show v0.1.1:release/SUMMARY.md` etc.) and the published GitHub v0.1.1 release-page text still say the formula is a placeholder; tagged/published history cannot be edited from this repo. `release/SUMMARY.md` at HEAD was the current v0.1.1 release-kit source (byte-identical to the v0.1.1 tag; rewritten at each release per PLAN.md Stage 5b), not a frozen archive, so its repo copy was edited.
- **R-030/R-044 still NOT verified**: newest runs remain queued, macos-app has no green run, and no new app zip exists. Re-check after queued runs complete.
