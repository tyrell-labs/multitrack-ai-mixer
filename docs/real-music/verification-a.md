# R-045 clause (a) — independent check (verification-a)

Scope: R-045 clause (a) only: "data/manifest.json has at least 3 real items each with verbatim licence text, licence URL, checksum and reviewer evidence". Clauses (b)-(d) not re-checked (see verification.md). R-045 is NOT marked verified by this document.

## Encoding
- data/manifest.json: 2664 bytes, no BOM.
- Decoded successfully as **UTF-8** (first attempt; cp1252/latin-1 fallback not needed).
- Re-encoding: **not needed**. (Not modified in this check.)
- The earlier UnicodeDecodeError did not reproduce when reading bytes and decoding as UTF-8.

## Manifest structure
Top-level keys: `version`, `policy`, `items`. Item keys present across all items:
`author, distribution, evidence_reviewed, evidence_url, id, intended_use, item_url, licence_id, licence_url, local_path, sha256, title`.
There is **no** field for licence text (verbatim or otherwise) and **no** reviewer field (no reviewer name/ID/date); only the boolean `evidence_reviewed` and `evidence_url`.

## Per-item table

| # | id | licence text present? | licence_url | checksum (sha256 in manifest) | recomputed sha256 of local cache file | reviewer evidence field | item result |
|---|---|---|---|---|---|---|---|
| 1 | kevin-macleod-stay-the-course | NO (no field; `licence_id`=CC-BY-4.0 only) | present: https://creativecommons.org/licenses/by/4.0/ | present `0cef3a3a…aa24fe` | MATCH (file present, 10.9 MB) | `evidence_reviewed`=true, `evidence_url` present; no reviewer name/date | FAIL (licence text missing) |
| 2 | scott-buckley-pathfinder | NO | present: https://creativecommons.org/licenses/by/4.0/ | present `1b86169d…d822` (full: 1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822) | MATCH (file present, 4.7 MB) | `evidence_reviewed`=true, `evidence_url` present; no reviewer name/date | FAIL (licence text missing) |
| 3 | clavier-music-relaxing-piano-351844 | NO | present: https://creativecommons.org/publicdomain/zero/1.0/ | present `a15b26b3…8f093` | MATCH (file `…commons-Relaxing-piano-music-351844.wav` present, 11.7 MB; manifest local_path) | `evidence_reviewed`=true, `evidence_url` present; no reviewer name/date | FAIL (licence text missing) |

Quoted licence text (first 80 chars): **none exists in the manifest for any item**, so nothing to quote. Licence evidence lives in docs/real-music/licence-texts.txt (summary) and cached pages in data/cache/evidence/ (cc-by-4.0-legalcode.html, cc0-1.0-deed.html) ("Licence evidence review record", reviewer "REAL-MUSIC build agent (automated fetch, no human sign-off)") not verbatim licence text inside the manifest.

Other observations (not part of clause (a) verdict):
- licence-texts.txt line 12 says evidence_reviewed = TRUE after an automated 2026-12-07 commons-fix run; reviewer is the build agent with no human sign-off (line 29). Automated review, not human, per the manifest policy.
- Checksums: recomputed SHA-256 matched the manifest for all three cached files (only ones present locally; nothing downloaded). Sizes: 10.9 MB, 4.7 MB, 11.7 MB (all small enough to hash).
- Items are all in the CC0 / CC-BY allowlist by `licence_id`.

## Verdict
**Clause (a): FAIL.**
- Count of items: 3 (≥3 OK).
- Licence URL: present on 3/3.
- Checksum: present and matches local files on 3/3.
- Reviewer evidence: only a boolean `evidence_reviewed` + `evidence_url` on 3/3; no reviewer identity/date field in the manifest (reviewer record exists only in licence-texts.txt, unstructured).
- Verbatim licence text: missing on 3/3.

Fix needed (for builder, not done here): add a `licence_text` field (verbatim text copied from the licence page for each item, e.g. CC BY 4.0 / CC0 1.0 notice) and a structured `reviewer` field (name/agent id, date, evidence URL) to each item, then rerun this check.

No files were modified other than this report. Nothing was downloaded.
