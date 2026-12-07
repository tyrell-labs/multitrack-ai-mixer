# R-013 real-song licence evidence — STEP 1 ONLY (no admission, no download)

Status: **EVIDENCE CHECK ONLY — nothing admitted, nothing downloaded.**
`data/manifest.json` NOT edited (still `"items": []`). `evidence_reviewed` NOT set anywhere.
No `sha256` exists (no download). Zero bytes of audio fetched; metadata only via
Wikimedia Commons API / file pages (`fetch_url`). Last API calls hit HTTP 429 (rate
limit) — gaps below are flagged, not guessed.

Gate reference: `tools/manifest_gate.py` — allowlist is CC0 / CC-BY only, requires exact
canonical `licence_url` and human review of `evidence_url` before `evidence_reviewed=true`.

---

## Candidate 1 — Kevin MacLeod "Stay The Course" — **PASS (evidence sufficient, human review still required)**

- **File page (evidence_url):** https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3
- **API:** `.../w/api.php?action=query&prop=imageinfo&iiprop=extmetadata&format=json&titles=File:Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3`
- **Exact extmetadata (verbatim, source `commons-desc-page` unless noted):**
  - `LicenseShortName` = `"CC BY 4.0"`
  - `UsageTerms` = `"Creative Commons Attribution 4.0"`
  - `Artist` = `" Kevin MacLeod "` (leading/trailing spaces as returned)
  - `LicenseUrl` = `"https://creativecommons.org/licenses/by/4.0"`
  - `ObjectName` = `"Kevin MacLeod - Stay ..."` (file-page title)
- **Size/duration (API `iiprop=size`):** `size = 10884791` bytes (~10.4 MB), `duration = 272.091425` s (~4 min 32 s), pageid `84678483`
- **Format:** `.mp3`, file page "MP3 audio file, 320 kbps overall"; mime not separately re-fetched (429) but extension + page agree.
- **Direct file URL:** `https://upload.wikimedia.org/wikipedia/commons/7/74/...` — **prefix observed; full URL truncated in tool output, NOT fully verified in this run.** Re-fetch `iiprop=url` in step 2 before admitting; do not admit on inference alone.
- **Allowlist check:** `licence_id = CC-BY-4.0` with `licence_url = https://creativecommons.org/licenses/by/4.0` matches the CC-BY allowlist entry (human must confirm the gate's exact string incl. trailing-slash rule — Commons returns no trailing slash).
- **My judgement:** evidence is sufficient to *propose* admission. Human must still (a) open evidence_url and confirm the licence applies to this file, (b) confirm canonical `licence_url` string, (c) set `evidence_reviewed=true` only after that. I do **not** set it.
- **Loader (`mixer/loader.py`):** MP3 supported via optional `soundfile` (WAV/AIFF native, FLAC/MP3 via soundfile). Usable as-is if soundfile present; otherwise convert to WAV/FLAC. No OGG issue.

**Manifest fields to use later (NOT written):**
`id` = e.g. `kevin-macleod-stay-the-course` (final id TBD by builder), `author` = `Kevin MacLeod`, `title` = `Stay The Course`, `licence_id` = `CC-BY-4.0`, `licence_url` = `https://creativecommons.org/licenses/by/4.0`, `item_url` = direct URL above (confirm full URL first), `evidence_url` = file-page URL above, `intended_use` = separation-pipeline test (docs/separation.md scope), `sha256` = TBD at download, `evidence_reviewed` = `false` until human review.

---

## Candidate 2 — Scott Buckley "Pathfinder" — **PASS (provisional; one field un-re-fetched due to 429)**

- **File page (evidence_url):** https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Pathfinder.oga
- **API:** `...&titles=File:Scott_Buckley_-_Pathfinder.oga`
- **Exact extmetadata (verbatim):**
  - `LicenseShortName` = `"CC BY 4.0"`
  - `UsageTerms` = `"Creative Commons Attribution 4.0"`
  - `Artist` = `" Scott Buckley "`
  - `LicenseUrl` = **not fetched** (HTTP 429 on final calls). ShortName + UsageTerms already identify CC-BY-4.0; re-fetch `LicenseUrl` in step 2 to close this gap — do not admit until confirmed.
  - `ObjectName` = `"Scott Buckley - Pathfinder"` (source `mediawiki-metadata`)
- **Size/duration/mime:** `size = 4719298` bytes (~4.5 MB), `duration = 204.32192743764173` s (~3 min 24 s), `mime = "application/ogg"`, pageid `108827662`
- **Direct file URL (verified):** https://upload.wikimedia.org/wikipedia/commons/1/11/Scott_Buckley_-_Pathfinder.oga (strip `?utm_source=...` tracker params if present)
- **Allowlist check:** CC-BY-4.0, same canonical `licence_url` as Candidate 1 (pending re-fetch above). Same human-review caveat.
- **My judgement:** sufficient to *propose* admission subject to re-fetching `LicenseUrl` + human review. I do **not** set `evidence_reviewed`.
- **Loader:** **`.oga` / Ogg Vorbis is UNSUPPORTED** by `mixer/loader.py` (WAV/AIFF native, FLAC/MP3 via soundfile only). Conversion required (to WAV/FLAC/MP3) before separation, or loader extension. Flagged: prefer Candidate 1 for step-2 admission to avoid conversion work; admit this one only with an explicit conversion step recorded.

**Manifest fields to use later (NOT written):**
`id` = e.g. `scott-buckley-pathfinder`, `author` = `Scott Buckley`, `title` = `Pathfinder`, `licence_id` = `CC-BY-4.0`, `licence_url` = `https://creativecommons.org/licenses/by/4.0` (confirm), `item_url` = direct URL above, `evidence_url` = file-page URL above, `intended_use` = separation-pipeline test, `sha256` = TBD, `evidence_reviewed` = `false` until human review.

---

## Failed candidate (honest record)

- **Gong'er "Mundane BBQ Steakhouse" (.ogg)** — **FAIL / not verified.** Commons API for `File:Gong'er's_Mundane_BBQ_Steakhouse.ogg` returned `"missing"` (pageid `-1`); Commons search returned no results. Cannot verify licence — **do not admit**. Possibly wrong filename/removed; needs a correct file-page URL before any step-2 use.

## Step-2 checklist (for builder/human, not done here)

1. Re-fetch Candidate 1 full direct URL + `MimeType`/`LicenseUrl` for Candidate 2 (429 cleared), then human review of both `evidence_url`s.
2. Download → compute `sha256` → write manifest items → run `tools/manifest_gate.py`.
3. Convert Pathfinder (.oga) to WAV/FLAC/MP3 before separation; record conversion in manifest/notes.
