# R-045 licence-text fix check (FIX-R045-LICENCE, verification-d)

Scope: R-045 licence-text defect only. This is the build agent's fix report.
R-045 is **not verified** by this report; human sign-off is still missing on all
three items (see table). No downloads and no audio render were done; only
`data/manifest.json` and the three cached audio files were checked.

## What was wrong

The `scott-buckley-pathfinder` entry in `data/manifest.json` held a
`licence_text` that was **byte-identical to Kevin MacLeod's** (both 2468
characters, naming "Stay The Course") instead of Scott Buckley's
"Pathfinder". This matched the FAIL finding in
`docs/real-music/verification-c.md` (item 3).

## What was fixed

Each `licence_text` is now the **verbatim section block** from
`docs/real-music/licence-texts.txt` (sections split on blank lines: part 1 =
section 1, part 2 = section 2, part 3 = section 3), byte-for-byte:

- `scott-buckley-pathfinder` -> section 3 block (329 chars, Scott Buckley /
  "Pathfinder"). Before the fix it was the Kevin MacLeod text (2468 chars).
- `kevin-macleod-stay-the-course` -> section 2 block (335 chars). Before the
  fix it was a 2468-char custom excerpt beginning "Verbatim licence excerpt,
  quoted exactly from docs/real-music/licence-texts.txt section 2 ...".
  That text was **not** byte-equal to the section-2 source block, so it was
  replaced with the exact section-2 block per the fix instruction.
- `clavier-music-relaxing-piano-351844` -> section 1 block (1908 chars).
  Before the fix it was a 1816-char custom excerpt beginning "Verbatim
  licence excerpt, quoted exactly from docs/real-music/licence-texts.txt
  section 1 ...". That text was **not** byte-equal to the section-1 source
  block, so it was replaced with the exact section-1 block per the fix
  instruction.

Only the three `licence_text` fields in `data/manifest.json` were changed.
All other fields (including `sha256` and `reviewer`) are unchanged; the file
round-trips as `json.dumps(..., ensure_ascii=False, indent=2)` plus newline.
`tools/manifest_gate.py --validate-only --check-files` passes on the edited
manifest.

## Per-item check table

| item | sha256 match | sha256 (manifest = actual) | licence_text source-match | human_signoff |
|------|--------------|----------------------------|---------------------------|---------------|
| kevin-macleod-stay-the-course | **yes** | `0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe` | **yes** — equals section 2 block (335 chars) | **MISSING** (no human name/date; `reviewer.human_signoff` starts "MISSING: ...") |
| scott-buckley-pathfinder | **yes** | `1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822` | **yes** — equals section 3 block (329 chars); no longer Kevin's text | **MISSING** (no human name/date; `reviewer.human_signoff` starts "MISSING: ...") |
| clavier-music-relaxing-piano-351844 | **yes** | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` | **yes** — equals section 1 block (1908 chars) | **MISSING** (no human name/date; `reviewer.human_signoff` starts "MISSING: ...") |

SHA-256 was recomputed with Python `hashlib.sha256` over the bytes of each
cached file (`local_path` in the manifest) and compared to the manifest
`sha256` field:

- `data/cache/kevin-macleod-stay-the-course-Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3` -> `0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe` (match)
- `data/cache/scott-buckley-pathfinder-Scott_Buckley_-_Pathfinder.oga` -> `1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822` (match)
- `data/cache/clavier-music-relaxing-piano-351844-commons-Relaxing-piano-music-351844.wav` -> `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` (match)

No SHA mismatch was found, so no `sha256` field was rewritten.
Licence-text source-match before the fix was "no" on all three (Scott's was
Kevin's copy; Kevin's and Clavier's were longer custom excerpts, not the
section blocks); after the fix each `licence_text` is `==` to its section
block measured by string equality (byte-for-byte as UTF-8).

## Human sign-off

**MISSING on all three items.** `reviewer.human_signoff` still begins
"MISSING: no human name/date sign-off exists in the repo; ..." No reviewer
name, date, or sign-off was invented. R-045 therefore stays unverified; a
human must still open each `evidence_url` and sign off before
`evidence_reviewed=true` can be set.
