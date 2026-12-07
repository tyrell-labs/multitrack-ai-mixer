# CI status — R-030 / R-044 (research only, no code edited)

Date checked: snapshot in `.tyrell/CI.md` headed
`checked 2026-12-07T23:57:19+01:00`. Author: CI-CHECK.
Method: read `.tyrell/CI.md`, `.github/workflows/package.yml`,
`.github/workflows/macos-app.yml`, `formula/mixer.rb`, prior evidence
docs (`docs/ci-evidence-253.txt`, `docs/r030-r044-evidence-final.md`,
`docs/r030-fix-evidence.md`); attempted live fetch of the newest run
pages and `releases/tag/v0.1.1` (returned generic/failed-to-load pages,
no log or asset list — see §c). No CI triggered, no build run.

## (a) Latest run per workflow (from `.tyrell/CI.md`, newest first)

| Workflow | Run id | Status / result | Commit | Time (UTC) | URL |
|---|---|---|---|---|---|
| Package | 47938902268 | `queued/-` | `0cc52c5` | 2026-12-07T22:54:02Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47938902268 |
| macos-app | 47938902254 | `queued/-` | `0cc52c5` | 2026-12-07T22:54:02Z | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47938902254 |

The 10 preceding entries in the same file are the same pattern —
pairs of Package/macos-app runs, all `queued/-`, for commits
`c83bb5f`, `c6c51b1`, `053db72`, `98e7ed3`, `8060a01` (e.g.
47938360431/47938360428, 47937989164/47937988974). **No completed
(success/failure) result is recorded for any of these 12 runs**, so
there is no green evidence for macOS, Linux or Windows at the newest
commits, and no per-OS job breakdown (Linux/macOS/Windows legs of the
Package matrix) in this snapshot.

For context only (not the newest runs): prior evidence
(`docs/ci-evidence-253.txt`, `docs/r030-r044-evidence-final.md`) records
older completed runs at commit `cebd280` —
Package 47796727423 success
(https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47796727423)
and macos-app 47796727593 success
(https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47796727593).
Those links are **not** in the newest `.tyrell/CI.md` list and do not
cover `0cc52c5`/HEAD, so they cannot be cited as current verification.

## (b) `*-macos*.zip` artifact / release asset in the newest run?

**No — not in the newest runs.** Runs 47938902268 / 47938902254 are
`queued`, so they have produced no artifact yet; nothing in
`.tyrell/CI.md` or `.tyrell/ci/` is attributed to them.

What does exist locally (from the older green run above, unconfirmed
as a published GitHub asset):

- `.tyrell/ci/MultitrackAIMixer-macos.zip` (93,262 bytes) — recorded
  in `docs/ci-evidence-253.txt` as staged from macos-app run
  47796727593, containing `MultitrackAIMixer.app/…` (29 entries per
  `docs/macos-zip-staging.md`).
- `release/assets/mixer-0.1.1-macos.zip` (91,455 bytes, sha256
  `624d24f7…` in `release/assets/SHA256SUMS.txt`) — a **local staged
  copy**, per the same evidence doc.

Live check of the GitHub release `v0.1.1`
(https://github.com/tyrell-labs/multitrack-ai-mixer/releases/tag/v0.1.1,
pre-release, 07 Dec 08:29) returned “Assets 6 — Loading / Uh oh!
There was an error while loading”, and its notes state *“No native
macOS or Windows builds yet; the Homebrew formula is a placeholder.”*
So **no `*-macos*.zip` release asset could be confirmed on GitHub**;
the local `release/assets/mixer-0.1.1-macos.zip` is not proven to be a
published asset.

## (c) Failure logs

**None available / none recorded.** All 12 newest runs are
`queued/-` — they have not run to a failure, so there is no failure
log to cite. No log excerpt is stored in the repo for these runs
(prior evidence notes the same gap for 47796727593). Attempted
`fetch_url` of runs 47938902268/47938902254 returned only generic
GitHub chrome (no conclusion, no steps, no logs), so no live log
could be extracted in this research-only check.

Interpretation per `.tyrell/CI.md` header: “A red or still queued run
means: wait or fix; cite the run link as evidence.” The correct
reading is **wait** — status is pending, not failed.

## `.github/workflows/package.yml` — checksums & Homebrew formula

**Checksums: present and real (not placeholders).**
Step “Generate SHA-256 checksum sidecars” hashes every built
`dist/*.whl` and `dist/*.zip` with `hashlib.sha256`, writes a
`<file>.sha256` sidecar, and the “Upload bundle, wheel and checksums”
step uploads `dist/*.whl`, `dist/*.zip`, `dist/*.sha256` as
`actions/upload-artifact@v4` (30-day retention). The workflow also
builds a universal wheel+sdist on a ubuntu/macos/windows matrix,
wraps a per-platform bundle, and smoke-tests the installed `mixer`
entry point in a fresh venv. It deliberately does **not** publish a
release or any permanent download URL.

**Homebrew formula: workflow comment says placeholder, the formula
file itself has real values — evidence is inconsistent.**
- `package.yml` header: *“Homebrew formula: present at
  formula/mixer.rb (placeholder url/sha256 until a tagged release
  wheel exists)”*.
- `formula/mixer.rb` as read: real URL
  `https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl`,
  sha256 `45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055`
  (matches the local release wheel), version `0.1.1`, no
  TODO/PLACEHOLDER/zero-hash tokens (confirmed by
  `docs/r030-fix-evidence.md` / `docs/r030-r044-evidence-final.md`).
- But the published `v0.1.1` release notes still call the formula a
  placeholder (see §b), and unauthenticated URL resolution could not
  be verified here (private repo; `install.json` requires `gh` signed in).

Verdict: checksum generation is genuinely implemented; the formula is
**real in the file, unproven as a working public install** — the
workflow header and release notes lag behind the stamped formula.

## Bottom line for R-030 / R-044

- Latest CI evidence is **pending, not green and not red**: newest
  Package/macos-app runs are queued with no logs and no new artifact.
- No `*-macos*.zip` from the newest runs; only local staged copies
  from the older `cebd280` green run, and no confirmed GitHub release
  asset.
- Checksums in `package.yml` are real; Homebrew formula has real
  URL+sha256 in `formula/mixer.rb` but is described as a placeholder
  in the workflow header and release notes, and live resolution is
  unverified.
- Re-check `.tyrell/CI.md` after the queued runs complete before
  claiming R-030/R-044 verified.
