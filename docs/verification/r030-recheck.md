# R-030 re-verification — clause 3 only (formula re-stamp)

Verifier: VERIFY-R030-RECHECK (independent, read-only). Date: 2026-12-07T23:46:21+00:00.
Repo HEAD at check time: `b027ffa` (worktree `.tyrell/wt/verify-r030-recheck`).
Scope: **R-030 clause 3 only** — "Homebrew formula has real URLs and checksums,
not placeholders". Clauses 1–2 (green Actions, checksums published) were already
PASS in `docs/verification/r030-verify.md` and were **not** re-litigated here.
Context: `formula/mixer.rb` was re-stamped by fix-r030-formula, old hash
`45559ffe…` → new hash `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`
on lines 14 and 41. This doc re-proves that with fresh commands.
Only file written by this re-check: this document. `formula/`, `release/` and
CI snapshots were not edited.

## Verdict: clause 3 PASS

All four checks below passed on the evidence quoted verbatim.

## 1. Wheel hash (computed fresh)

Command: `sha256sum release/assets/mixer-0.1.1-py3-none-any.whl` (exit 0)

```
51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8  release/assets/mixer-0.1.1-py3-none-any.whl
```

The computed hash is `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`
(wheel on disk: 94,591 bytes).

## 2. Formula url / sha256 lines (grep with line numbers)

Command: `grep -n 'url \|sha256 ' formula/mixer.rb` (exit 0)

```
13:#   url    "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
14:#   sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
15:# The sha256 is the hash of release/assets/mixer-0.1.1-py3-none-any.whl
40:  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
41:  sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
```

- **URL (line 40, the operative stanza; mirrored in the header at line 13):**
  exactly `https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl`
  — a real `https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/…`
  release URL, **not** a placeholder. A targeted
  `grep -nF 'https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl'`
  matched lines 13 and 40 (exit 0), and
  `grep -ni 'placeholder\|TODO\|REPLACE\|TO_BE_STAMPED' formula/mixer.rb` found
  no matches (exit 1).
- **sha256 (line 41):** `"51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"`
  — character-for-character identical to the hash recomputed in §1. The
  re-stamp claim (new hash on lines 14 and 41) is confirmed: both lines carry it.

## 3. No stale hash; header matches too

Command: `grep -n '45559ffe' formula/mixer.rb` → **no matches, grep exit 1**;
`grep -c '45559ffe' formula/mixer.rb` → `0`.

Header comment (lines 12–15) independently carries the same new values:

```
12:# Stamped for release v0.1.1 (see docs/r030-fix-evidence.md):
13:#   url    "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
14:#   sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
15:# The sha256 is the hash of release/assets/mixer-0.1.1-py3-none-any.whl
```

So the stamped comment and the operative stanza agree with each other and with
the wheel on disk; no remnant of `45559ffe…` remains anywhere in the file.

## 4. Checksum sidecars re-verified

Command: `cd release/assets && sha256sum -c SHA256SUMS.txt` → **exit 0, 10× `: OK`, 0 non-OK**

```
mixer-0.1.1-macos.zip: OK
mixer-0.1.1-py3-none-any.whl: OK
mixer-linux-py3.11.18-bundle.zip: OK
mixer-macos-py3.11.9-bundle.zip: OK
mixer-windows-py3.11.9-bundle.zip: OK
mixer-0.1.1-macos.zip.sha256: OK
mixer-0.1.1-py3-none-any.whl.sha256: OK
mixer-linux-py3.11.18-bundle.zip.sha256: OK
mixer-macos-py3.11.9-bundle.zip.sha256: OK
mixer-windows-py3.11.9-bundle.zip.sha256: OK
```

The wheel line in the manifest agrees too (line 2 of `SHA256SUMS.txt`:
`51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8  mixer-0.1.1-py3-none-any.whl`),
and each of the 5 `.sha256` sidecars individually verified OK (exit 0 each).

## Caveats / observations (not clause-3 failures)

- **Homepage mismatch (observation only):** line 36 still reads
  `homepage "https://github.com/ELDON/multitrack-ai-mixer"` while the download
  URL uses `github.com/tyrell-labs/…`. Recorded as an observation: it does not
  break the clause-3 done-when ("real URLs and checksums, not placeholders") —
  the url/sha256 pair itself is real and correct — but it should be aligned
  with the real repo owner in a follow-up.
- **`brew install` was NOT run** by this re-check (no Homebrew run is claimed).
  URL liveness depends on the user publishing the asset at the stamped
  GitHub Releases URL; that publish step is the user's, per task.

## Summary

Clause 3 **PASS**: url is the real tyrell-labs v0.1.1 wheel URL (lines 13/40),
the sha256 on line 41 (and header line 14) exactly equals the recomputed wheel
hash `51f81001…e3b8`, zero occurrences of the stale `45559ffe…` remain, and
`sha256sum -c SHA256SUMS.txt` passes 10/10 with exit 0.

---

## R-030 fresh re-compute (2026-12-08)

Independent re-computation per R-030: sha256sum on the release wheel and
sha256sum -c on SHA256SUMS.txt. Did NOT modify formula/mixer.rb.

### Wheel hash

Command: `sha256sum release/assets/mixer-0.1.1-py3-none-any.whl`

```
51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8  release/assets/mixer-0.1.1-py3-none-any.whl
```

### sha256sum -c result

Command: `cd release/assets && sha256sum -c SHA256SUMS.txt`

```
mixer-0.1.1-macos.zip: OK
mixer-0.1.1-py3-none-any.whl: OK
mixer-linux-py3.11.18-bundle.zip: OK
mixer-macos-py3.11.9-bundle.zip: OK
mixer-windows-py3.11.9-bundle.zip: OK
mixer-0.1.1-macos.zip.sha256: OK
mixer-0.1.1-py3-none-any.whl.sha256: OK
mixer-linux-py3.11.18-bundle.zip.sha256: OK
mixer-macos-py3.11.9-bundle.zip.sha256: OK
mixer-windows-py3.11.9-bundle.zip.sha256: OK
```

Result: 10 OK, 0 non-OK, exit 0.

Files changed: docs/verification/r030-recheck.md (appended this note only).
release/assets/* and formula/mixer.rb were NOT modified.
