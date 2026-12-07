# R-030 verification — Cross-platform builds and releases

Verifier: VERIFY-R030 (independent). Date: 2026-12-08. Source snapshot: `.tyrell/CI.md`
checked 2026-12-08T00:29:24+01:00; repo HEAD `a73b8d3`. No audio testing (per task).
Owned outputs only: this file + `release/assets/`. `formula/mixer.rb`, `.github/`,
`mixer/`, `release/listening-pack/`, `docs/real-music/` untouched.

## Clause 1 — Actions runs for macOS, Linux and Windows green and linked: PASS

Recorded from `.tyrell/CI.md` (newest first):

| Run | Workflow | Commit | Result | URL |
|---|---|---|---|---|
| 47940762147 | macos-app | 3c66497 | completed / success | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47940762147 |
| 47938360431 | Package | c6c51b1 | completed / success | https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/47938360431 |

- Package matrix (`.github/workflows/package.yml`) is `[ubuntu-latest, macos-latest,
  windows-latest]`; the three platform bundles in `.tyrell/ci/` (Linux, macOS, Windows —
  see Clause 2) corroborate all three OS jobs produced artifacts.
- Newer runs are still queued (not green, not red): 47943648744 (macos-app, a73b8d3,
  queued), 47943648555 (Package, a73b8d3, queued), plus a queue of Package/macos-app
  runs on 35961e7 / 839481b (47942822996, 47942822932, 47940762040, 47940761934,
  47940761928, 47940762071). The cited green runs are therefore on older commits
  (3c66497, c6c51b1), not HEAD a73b8d3 — recorded as a caveat, not a failure of the
  runs as cited.
- `.tyrell/ci/` contents (8 files): `MultitrackAIMixer-macos.zip` (94,964 B),
  `mixer-linux-py3.11.18-bundle.zip` (93,111 B), `mixer-macos-py3.11.9-bundle.zip`
  (93,113 B), `mixer-windows-py3.11.9-bundle.zip` (93,759 B),
  `mixer-0.1.1-py3-none-any.whl` (94,591 B), plus 4 `.sha256` sidecars.

Verdict: **PASS** (both cited runs green; all three OSes represented; newer queued runs noted).

## Clause 2 — Checksums published with the release: PASS (after collection in this run)

### 2a. Sidecar verification inside `.tyrell/ci/` (sha256sum -c, run in that directory)

```
cd /work/.tyrell/ci && sha256sum -c *.sha256   # exit 0
mixer-0.1.1-py3-none-any.whl.sha256: OK        (51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8)
mixer-linux-py3.11.18-bundle.zip.sha256: OK    (1b41a706f6eb6c9da42d91337367c3e32b62cdcf40da58296d5ca481deb87585)
mixer-macos-py3.11.9-bundle.zip.sha256: OK     (c3101dea46e89a869b8003cdb67f670d116ee9d36c77a8f6d46f899d2dac3526)
mixer-windows-py3.11.9-bundle.zip.sha256: OK   (d9427c6ced8398716f182e5cd6cc6ad68af1aadb350af7530536a86bcdae33db)
```
- Artifact missing a sidecar: **`MultitrackAIMixer-macos.zip` — no
  `MultitrackAIMixer-macos.zip.sha256` in `.tyrell/ci/`** (the only gap; 4 of 5 artifacts
  had sidecars, all verified OK, exit 0).

### 2b. .app bundle check (`unzip -l` equivalent, Python zipfile)

`MultitrackAIMixer-macos.zip`: 30 entries, all under `MultitrackAIMixer.app/`, including
`MultitrackAIMixer.app/Contents/Info.plist`,
`MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`,
`MultitrackAIMixer.app/Contents/Resources/README.txt` and
`MultitrackAIMixer.app/Contents/Resources/mixer-payload/mixer-0.1.1.dist-info/METADATA`.
Confirmed: a real `.app` bundle. (No `unzip` binary in this environment; zipfile listing used.)

### 2c. Collection into `release/assets/` (step 3) — nothing missing

Copied from `.tyrell/ci/` → `release/assets/` (no platform bundle was missing; no filename invented):
- `MultitrackAIMixer-macos.zip` → `mixer-0.1.1-macos.zip` (94,964 B; legacy tracked name kept)
- `mixer-linux-py3.11.18-bundle.zip` (93,111 B) + sidecar
- `mixer-macos-py3.11.9-bundle.zip` (93,113 B) + sidecar
- `mixer-windows-py3.11.9-bundle.zip` (93,759 B) + sidecar
- `mixer-0.1.1-py3-none-any.whl` (94,591 B) + sidecar
- Generated `mixer-0.1.1-macos.zip.sha256` (`93fd5b53...7188a`) for the zip that had no CI sidecar.
All 5 artifacts pass `sha256sum -c <sidecar>` inside `release/assets/` (5/5 OK).

Note (measured): the CI wheel (94,591 B, 33 entries) is **not** byte-identical to the
pre-existing HEAD wheel (88,319 B, 31 entries) — 9 entries differ, incl. new
`mixer/safety.py`, `mixer/version_tuple.py`. This contradicts `release/SUMMARY.md`'s
"CI-built wheels are byte-identical" claim and is the root cause of the Clause 3 failure.
Each platform bundle's internal wheel hashes to the same CI wheel (`51f81001...`).

### 2d. Regenerated `release/assets/SHA256SUMS.txt` (step 4)

Regenerated to cover every file in `release/assets/` (10 lines: 5 artifacts + 5 sidecars;
`SHA256SUMS.txt` itself excluded as it cannot hash itself), then verified from inside
`release/assets/`:

```
sha256sum -c SHA256SUMS.txt   # exit 0 — 10/10 OK
93fd5b53b2fe31c1e0b8625a6222f0c81baabc6e5a3e8a5896ecfd2a4677188a  mixer-0.1.1-macos.zip
51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8  mixer-0.1.1-py3-none-any.whl
1b41a706f6eb6c9da42d91337367c3e32b62cdcf40da58296d5ca481deb87585  mixer-linux-py3.11.18-bundle.zip
c3101dea46e89a869b8003cdb67f670d116ee9d36c77a8f6d46f899d2dac3526  mixer-macos-py3.11.9-bundle.zip
d9427c6ced8398716f182e5cd6cc6ad68af1aadb350af7530536a86bcdae33db  mixer-windows-py3.11.9-bundle.zip
(+ 5 sidecar lines, all OK)
```
Before this run, `SHA256SUMS.txt` covered only 2 files (stale hashes `624d24f7...` /
`45559ffe...` for the old wheel/maczip) and no Linux/Windows bundles were in
`release/assets/` at all. Both gaps are now closed. Actual publication on a GitHub
Release remains the user's step (out of repo scope).

Verdict: **PASS** (as left by this verification run; gaps found and fixed, see above).

## Clause 3 — Homebrew formula real URLs/checksums, not placeholders: FAIL

Quoted from `formula/mixer.rb` (lines 40–41; identical stamp in header comments, lines 13–14):

```ruby
  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
  sha256 "45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055"
```

- Placeholder check: `grep -i 'placeholder|TODO|REPLACE|TO_BE_STAMPED'` → no matches
  (exit 1). URL is a real GitHub Releases download URL; filename
  `mixer-0.1.1-py3-none-any.whl` matches the release asset naming. This part passes.
- Checksum currency check: **FAIL**. Formula sha256 `45559ffe...` is the hash of the
  *old* HEAD wheel (88,319 B). The current release wheel in `release/assets/` (the CI
  Package green-run wheel, per step 3) hashes to
  `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`.
  `brew install` against the current asset would fail checksum verification.
  The formula's checksum is real but stale — it does not match the release it points to.
- Minor observation (not counted): `homepage` is
  `https://github.com/ELDON/multitrack-ai-mixer` while `url` uses `tyrell-labs/...`.

Fix (for formula owner — file not owned by this verifier): re-stamp line 41 (and header
lines 13–14) to `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`,
then re-run `brew fetch`/`brew install` against the published v0.1.1 asset.

Verdict: **FAIL** (clause 3, checksum does not match current release asset).

## install_check.sh (step 6)

```
bash release/install_check.sh release/assets/mixer-0.1.1-py3-none-any.whl
# imported from /tmp/tmp.rd6ZNGGKqf/site/mixer/__init__.py
# install check passed: mixer-0.1.1-py3-none-any.whl
# exit code: 0
```
Clean-folder install from another cwd, synth → run → report all produced outputs. **PASS.**

## Summary

| Clause | Verdict |
|---|---|
| 1. Green macOS/Linux/Windows runs, linked | PASS |
| 2. Checksums published with release | PASS |
| 3. Formula real URLs/checksums, not placeholders | FAIL (stale sha256) |
| install_check.sh | PASS (exit 0) |

R-030: FAIL
---

## Correction — 2026-12-07 (FIX-R030-FORMULA): clause 3 checksum currency now PASS

This correction appends to, and does not rewrite, the verification history
above (including the earlier clause-3 FAIL and the `R-030: FAIL` summary).
It records only the fix for the sole failing clause: stale formula checksum.

### Change (exact lines changed)

File: `formula/mixer.rb` — 2 lines changed, both replacing the stale
sha256 `45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055`
with `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`:

- line 14 (header comment): `#   sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"`
- line 41 (`url` block): `sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"`

No other lines in `formula/mixer.rb` were changed. No files under
`mixer/`, `release/assets/`, `.github/`, `release/listening-pack/` or
`docs/real-music/` were touched.

### Evidence

Formula sha256 (line 41):

```
  sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
```

Asset checksum (`sha256sum release/assets/mixer-0.1.1-py3-none-any.whl`, exit 0):

```
51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8  release/assets/mixer-0.1.1-py3-none-any.whl
```

The two hashes match exactly:
- formula sha256: `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`
- `sha256sum` asset: `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`

Grep output (`grep -n '45559ffe' formula/mixer.rb` — no matches, exit 1;
`grep -n '51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8' formula/mixer.rb` — exit 0;
`grep -n 'https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl' formula/mixer.rb` — exit 0):

```
$ grep -n '45559ffe' formula/mixer.rb
# (no output)
# exit: 1

$ grep -n '51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8' formula/mixer.rb
14:#   sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
41:  sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
# exit: 0

$ grep -n 'https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl' formula/mixer.rb
13:#   url    "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
40:  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
# exit: 0
```

### Verdict on clause 3 (checksum currency)

**PASS.** The formula checksum is no longer stale: `formula/mixer.rb`
line 41 now equals the sha256 of the current release asset
`release/assets/mixer-0.1.1-py3-none-any.whl`, and no occurrence of the
stale `45559ffe...` hash remains in the formula. The URL is unchanged
and remains
`https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl`.
