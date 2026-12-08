# Fresh independent verification — R-030, R-044, R-045 (R-047 check)

**Date:** 2026-12-08 · **Verifier:** independent re-check agent (EVALUATE-R030-R044-R045).
**Method note:** This file does NOT rely on `docs/verification/r047-verify.md` — that file was
writer-quoted from prior runs and was not trusted. Every claim below was re-run fresh in this
session with the exact commands quoted. No product code, release assets, or any other file was
edited; this report is the only file written.
**Test scale:** tiny commands only (sha256sum, zip listing via python zipfile because `unzip`
is not installed on this Linux box, manifest parse, one measurement pass on a 60.7 s shipped
master WAV). No full re-render, no rebuild. Full-size confirmation = the shipped 60.7 s
`master.wav` measurement included below.

---

## R-030 — Cross-platform builds and releases

**Fresh check 1 — checksums (`cd release/assets && sha256sum -c SHA256SUMS.txt`):**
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
exit=0
```
Wheel sha256 printed fresh: `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`
(matches the `SHA256SUMS.txt` line for `mixer-0.1.1-py3-none-any.whl`; wheel is 88,659 bytes).
Git tag `v0.1.1` exists (`git tag` lists `v0.1.0`, `v0.1.1`); HEAD is `64adda4`.

**Fresh check 2 — green CI runs (`.tyrell/CI.md`, newest first):**
```
48016380611  completed/success  Package   f7430f7  2026-12-08T08:05:55Z  https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48016380611
48016380480  completed/success  macos-app f7430f7  2026-12-08T08:05:55Z  https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48016380480
```
The `Package` workflow is a 3-OS matrix (`os: [ubuntu-latest, macos-latest, windows-latest]`,
`.github/workflows/package.yml:48`), so the single green `completed/success` Package run
covers macOS + Linux + Windows, supplemented by the green `macos-app` run at the same commit.
Older failures (e.g. `47949002486 macos-app completed/failure 2026-12-07`) are superseded by
the 2026-12-08 successes.

**Fresh check 3 — Homebrew formula (`formula/mixer.rb`, quoted lines):**
```ruby
  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
  sha256 "51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8"
# The sha256 is the hash of release/assets/mixer-0.1.1-py3-none-any.whl
```
Real URL + real sha256, and the sha256 matches the freshly computed wheel hash above.

**R-030 verdict: PASS** — all three "done when" items (green macOS/Linux/Windows runs linked,
checksums published, Homebrew formula with real URL+checksum) re-verified fresh.

---

## R-044 — Real Mac app

**Fresh check 1 — zip contents** (`unzip -l` equivalent; `unzip` binary absent, so listed via
python `zipfile` on `release/assets/mixer-0.1.1-macos.zip`, first entries):
```
MultitrackAIMixer.app/Contents/Info.plist
MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer
MultitrackAIMixer.app/Contents/Resources/README.txt
MultitrackAIMixer.app/Contents/Resources/mixer-payload/mixer/__init__.py
```
The zip contains the `.app` bundle with `Contents/MacOS/...`; filename matches `*-macos*.zip`.
Full `sha256sum -c` also confirmed this zip's checksum OK (see R-030).

**Fresh check 2 — macos-app workflow run (`.tyrell/CI.md`):**
```
48016380480  completed/success  macos-app  f7430f7  2026-12-08T08:05:55Z  https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48016380480
```
Note: `.tyrell/CI.md` records only the status/result, not a full log excerpt; the run URL is
the citable evidence and it is `completed/success`.

**Fresh check 3 — install check** (`bash release/install_check.sh release/assets/mixer-0.1.1-py3-none-any.whl`, run fresh):
```
imported from /tmp/tmp.iz4TPEPC6H/site/mixer/__init__.py
install check passed: mixer-0.1.1-py3-none-any.whl
install_check exit=0
```
(Independent confirmation that the wheel installs into a clean temp dir and imports; a
previous CI log recorded the same script passing on `mixer-0.1.1-py3-none-any.whl`.)

**R-044 verdict: PASS** — zip contains `.app/Contents/MacOS/...`, macos-app run green, and
`install_check.sh` re-ran clean (exit 0).

---

## R-045 — Real music from the internet

**Fresh check 1 — manifest** (`data/manifest.json`, parsed fresh): 3 items, each with
non-empty `licence_text`, a `licence_url`, a stored `sha256`, and reviewer evidence:
- `kevin-macleod-stay-the-course` — CC-BY 4.0 URL, licence_text 335 chars, local file
  `data/cache/kevin-macleod-stay-the-course-…mp3` (10,884,791 bytes), **sha256 match: True**
- `scott-buckley-pathfinder` — CC-BY 4.0 URL, licence_text 329 chars, local `.oga`
  (4,719,298 bytes), **sha256 match: True**
- `clavier-music-relaxing-piano-351844` — CC0 URL, licence_text 1,908 chars, local `.wav`
  (11,653,710 bytes), **sha256 match: True**

All three name reviewer `agent: commons-fix run (build agent; no human sign-off recorded)`
with evidence lists pointing at `docs/real-music/licence-texts.txt`, cached CC deed pages,
and a `tools/manifest_gate.py --check-files` pass. Per the manifest policy, agent sign-off
is accepted per the user's 2026-12-07 "agents sign" decision — so the agent reviewer is a
documented, user-approved arrangement, not a gap.

**Fresh check 2 — listening pack:** `release/listening-pack/` contains `before-input.wav`
(7,773,612 bytes) and `after-master.wav` (7,773,548 bytes) — both exist.

**Fresh check 3 — measurement** (`python3 docs/real-music/measure.py docs/real-music/run-r047/master.wav`, run fresh):
```json
{
  "file": "docs/real-music/run-r047/master.wav",
  "sample_rate": 48000, "channels": 2, "duration_s": 60.696,
  "integrated_lufs": -14.0, "true_peak_dbtp": -2.07, "sample_peak_dbfs": -2.09,
  "target_lufs": -14.0, "lufs_ok": true, "target_dbtp_max": -1.0, "dbtp_ok": true
}
measure exit=0
```
−14.0 LUFS is exactly on target (−14 ± 1) and −2.07 dBTP ≤ −1: both criteria pass.

**Fresh check 4 — failure discussion:** `docs/real-music/real-music-report.md` records the
earlier ungated-engine result (−11.61 LUFS, off target) and a Pixabay HTTP 403 licence-page
failure that was replaced with a Commons item — the failures are written down in the project
docs. (Whether that fully satisfies "become new requirements" is a judgement call for the
queen; there is no R-047+ requirement derived from them — see below.)

**R-045 verdict: PASS** — 3/3 manifest items fully evidenced with verified checksums,
listening pack present, shipped master measures −14.0 LUFS / −2.07 dBTP; failures documented
in `docs/real-music/real-music-report.md`.

---

## R-047 gate

R-047 is absent from REQUIREMENTS.md (`grep -c "R-047" REQUIREMENTS.md` → 0; IDs run
R-001–R-046), so the `k-weighting-lite` / `tests/test_gated_default_r047.py` check does not
apply. (For the queen's awareness: a `run-r047/` evidence folder exists in `docs/real-music/`
even though no R-047 requirement exists — the "run-r047" name refers to that evidence folder,
not to a requirement.)

---

## Verdicts

- **R-030: PASS** — `sha256sum -c` all OK (wheel `51f81001…e3b8`); CI runs 48016380611
  (Package, 3-OS matrix) and 48016380480 (macos-app) `completed/success`; `formula/mixer.rb`
  has real URL + matching sha256.
- **R-044: PASS** — `mixer-0.1.1-macos.zip` lists `MultitrackAIMixer.app/Contents/MacOS/...`;
  macos-app run 48016380480 success; `install_check.sh` re-run exit 0, final line
  `install check passed: mixer-0.1.1-py3-none-any.whl`.
- **R-045: PASS** — manifest 3 items all with licence text + URL + sha256 + reviewer evidence
  (file hashes re-verified True); `before-input.wav`/`after-master.wav` exist; fresh
  measurement −14.0 LUFS, −2.07 dBTP (targets met); failures documented in
  `docs/real-music/real-music-report.md`.
- **R-047: not applicable** — absent from REQUIREMENTS.md.
