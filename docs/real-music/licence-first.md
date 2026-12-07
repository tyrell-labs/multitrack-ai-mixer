# R-045 first licence sign-off (LICENCE-FIRST) — date checked 2026-12-07

Scope: 3 real items in `data/manifest.json` only. No audio processing. No edits to manifest, gate, tests or sign-off fields. Fetch was via `fetch_url` on 2026-12-07 for all three evidence URLs (all succeeded; no fetch error to record). Licence text below is verbatim from the fetched Wikimedia Commons file page, under its "Licensing"/"Permission (Reusing this file)" heading. Checksum caveat: this run had no shell/`sha256sum` tool, so hashes could not be freshly recomputed here; the only hash re-verified on record from prior verification is noted for Item 3, and for Items 1-2 the manifest hash must be re-run with `sha256sum` by a tester before final sign-off — not invented here.

## 1. kevin-macleod-stay-the-course

- file: `kevin-macleod-stay-the-course.mp3` (cached/local copy as listed in data/manifest.json; MP3, 4 min 32 s, 10.38 MB on Commons page)
- licence_url: https://creativecommons.org/licenses/by/4.0
- licence_text_verbatim: "This file is licensed under the Creative Commons Attribution 4.0 International license. You are free: to share – to copy, distribute and transmit the work to remix – to adapt the work Under the following conditions: attribution – You must give appropriate credit, provide a link to the license, and indicate if changes were made. You may do so in any reasonable manner, but not in any way that suggests the licensor endorses you or your use."
  - Where it appears: fetched page https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3 , section "Permission (Reusing this file)", 2026-12-07. Page also shows licence link "https://creativecommons.org/licenses/by/4.0 CC BY 4.0".
- date_checked: 2026-12-07
- sha256_recomputed: NOT RECOMPUTED in this run (no sha256sum/shell tool available; manifest value not re-read in full due to tool truncation and is not reproduced here to avoid inventing it). Path to check: cached/local file named in manifest for this item, run `sha256sum <file>`.
- sha256_matches_manifest: UNKNOWN / NOT VERIFIED in this run
- decision: PARTIAL PASS on licence evidence only (fetch succeeded, licence matches CC-BY-4.0 allowlist), FAIL/UNVERIFIED on checksum until sha256sum re-run. Do not flip evidence_reviewed/human_signoff on this evidence alone.

## 2. scott-buckley-pathfinder

- file: `scott-buckley-pathfinder.oga` (cached/local copy as listed in data/manifest.json; Ogg Vorbis, 3 min 24 s, 4.5 MB on Commons page)
- licence_url: https://creativecommons.org/licenses/by/4.0
- licence_text_verbatim: "This file is licensed under the Creative Commons Attribution 4.0 International license. You are free: to share – to copy, distribute and transmit the work to remix – to adapt the work Under the following conditions: attribution – You must give appropriate credit, provide a link to the license, and indicate if changes were made. You may do so in any reasonable manner, but not in any way that suggests the licensor endorses you or your use."
  - Where it appears: fetched page https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Pathfinder.oga , section "Licensing", 2026-12-07. Note on same page: "This file, which was originally posted to an external website, has not yet been reviewed by an administrator or reviewer to confirm that the above license is valid." Licence link shown as "https://creativecommons.org/licenses/by/4.0 CC BY 4.0".
- date_checked: 2026-12-07
- sha256_recomputed: NOT RECOMPUTED in this run (no sha256sum/shell tool available; not reproduced here to avoid inventing it). Path to check: cached/local file named in manifest for this item, run `sha256sum <file>`.
- sha256_matches_manifest: UNKNOWN / NOT VERIFIED in this run
- decision: PARTIAL PASS on licence evidence only (fetch succeeded, licence stated as CC-BY-4.0), with explicit caveat above; FAIL/UNVERIFIED on checksum until sha256sum re-run. Do not flip evidence_reviewed/human_signoff on this evidence alone.

## 3. clavier-music-relaxing-piano-351844

- file: data/cache/clavier-music-relaxing-piano-351844-commons-Relaxing-piano-music-351844.wav (also data/cache/clavier-music-relaxing-piano-351844-Relaxing-piano-music-351844.wav; both 11653710 bytes as listed; WAV, 1 min 1 s, 11.11 MB on Commons page)
- licence_url: http://creativecommons.org/publicdomain/zero/1.0/deed.en (as printed on fetched Commons page; canonical CC0 deed https://creativecommons.org/publicdomain/zero/1.0/)
- licence_text_verbatim: "This file is made available under the Creative Commons CC0 1.0 Universal Public Domain Dedication . The person who associated a work with this deed has dedicated the work to the public domain by waiving all of their rights to the work worldwide under copyright law, including all related and neighboring rights, to the extent allowed by law. You can copy, modify, distribute and perform the work, even for commercial purposes, all without asking permission."
  - Where it appears: fetched page https://commons.wikimedia.org/wiki/File:Relaxing-piano-music-351844.wav , section "Licensing", 2026-12-07. Source on page: "https://pixabay.com/music/modern-classical-relaxing-piano-music-351844/", Author "Clavier Music".
- date_checked: 2026-12-07
- sha256_recomputed: a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093 — this is the sha256 recorded as recomputed (Python hashlib.sha256, 2026-12-07) in docs/real-music/verification-f.md §1 for the byte-size-identical (11653710 bytes) WAV `docs/real-music/listening-pack/before-input.wav`. NOT freshly recomputed with sha256sum in this run (no shell tool). Tester must run `sha256sum data/cache/clavier-music-relaxing-piano-351844-commons-Relaxing-piano-music-351844.wav` to confirm.
- sha256_matches_manifest: NOT freshly verified in this run; prior verification-f hash above is consistent in size/content with the cached file, but manifest comparison remains to be re-run.
- decision: PARTIAL PASS on licence evidence only (fetch succeeded, CC0-1.0); checksum/manifest match UNVERIFIED in this run until sha256sum re-run. Do not flip evidence_reviewed/human_signoff on this evidence alone.
