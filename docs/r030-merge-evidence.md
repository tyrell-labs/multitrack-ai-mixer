# R-030 merge evidence — wake-up 194

Re-verification (on disk, this run) of the merge that stamped `formula/mixer.rb`
for v0.1.1. This document records the merge and the on-disk checks only.
**R-030 stays `in_progress` — the live-platform evidence listed at the end is
still missing and requires user-dispatched workflow runs.**

## The merge

- **Merge commit:** `9517181` (`9517181425250bfca7d483219587610582660d4f`)
  - Subject: *merge-r030-formula: Merge conflict in formula/mixer.rb was resolved in the working tree/index*.
  - Parents: `cebd280` (main, "Leftovers before merging parallel work") and
    `784b162` (branch `fix-r030-formula`, "Wake 192 R-030/R-044 partial: stamped
    formula/mixer.rb for v0.1.1").
  - Branch merged: **`fix-r030-formula`** (commit `784b162`), merged into `main`.
- The conflict in `formula/mixer.rb` was resolved **in favour of the v0.1.1
  stamp** from the fix branch. Confirmed by `git diff 9517181 784b162 --
  formula/mixer.rb` producing **no output** (exit 0): the merge result is
  byte-identical to the fix branch's version of the file.
- Context: wake-up 193's merge agent verified the result on disk but ran out
  of time before writing this evidence file. This doc fills that gap.

## On-disk checks (re-run this session, wake-up 194)

All commands were run from `/work` against the working tree, not copied from
the old report.

| # | Check | Command | Result |
|---|-------|---------|--------|
| 1 | No `TO_BE_STAMPED` placeholders left in `formula/` | `grep -rn TO_BE_STAMPED formula/` | **No matches**, exit code 1 (grep) — expected. |
| 2 | No `0.1.0` leftovers in `formula/mixer.rb` | `grep -n "0\.1\.0" formula/mixer.rb` | **No matches**, exit code 1 (grep) — expected. |
| 3 | Formula contains the v0.1.1 release URL and sha256 | `grep -n "45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055" formula/mixer.rb`; `grep -n "url\|sha256" formula/mixer.rb` | **Found** at lines 14 (comment) and 41 (stanza). URL (lines 13, 40): `https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl`; `version "0.1.1"` (line 39). Exit code 0. |
| 4 | Both workflows parse with PyYAML | `python3 -c "import yaml; … yaml.safe_load(open(f)) …"` over `.github/workflows/*.yml` | **Both OK**: `package.yml` (job `package`, matrix `ubuntu-latest` / `macos-latest` / `windows-latest`, Python 3.11, triggers `push: main` + `workflow_dispatch`) and `macos-app.yml` (job `macos-app`, `macos-latest`, same triggers). Exit code 0. |
| 5 | Formula sha256 matches the staged wheel | Recomputed `hashlib.sha256()` over `release/assets/mixer-0.1.1-py3-none-any.whl` | **`45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055`** (139,842 bytes) — matches the formula stanza exactly. Exit code 0. |
| 6 | Ruby syntax check | `which ruby` | **Not possible — Ruby is not available in this environment**, so `ruby -c formula/mixer.rb` could not be run. The formula's syntax is unverified beyond the text checks above. |

## Still-missing evidence (honestly listed)

Per R-030's "done when" criteria, the following remain outstanding. None of
them was attempted in this session (no CI was triggered):

1. **Live Actions runs for macOS, Linux and Windows, green and linked.**
   The parseable workflow definitions exist (check 4), but no run has been
   dispatched or observed. The `package` workflow (matrix covers all three
   OSes) and the `macos-app` workflow both accept `workflow_dispatch`, so
   they need **the user to dispatch them** from the Actions tab.
2. **Published checksums with the release.** The sha256 of the locally
   staged wheel matches the formula (check 5), but checksums published with
   the actual GitHub release were not verified — the v0.1.1 release asset
   itself is published by the user, and human verification of the download
   is still pending.
3. **Ruby syntax validation** (`ruby -c formula/mixer.rb`) — blocked on an
   environment without Ruby; it should run wherever Homebrew/Ruby exists.

R-030 is therefore **not verified** by this document. This file is the
documentation/evidence record for the merge (commit `9517181`); the
requirement remains `in_progress` pending the user-dispatched Actions runs
above.
