# R-013 licence candidates — separation pipeline (research only)

Status: CANDIDATES ONLY — nothing admitted. No item admitted — human must
review evidence_url before evidence_reviewed=true. No audio downloaded.
Zero bytes of audio downloaded; metadata only (Wikimedia Commons API /
file pages via fetch_url). `data/manifest.json` untouched (still
`"items": []`), `evidence_reviewed` not set to true anywhere.

## Manifest gate learned (tools/manifest_gate.py, data/README.md, LICENSES.md)

- Manifest: `data/manifest.json` = `{version, policy, items[]}`.
- Allowlist only: `CC0-1.0` → https://creativecommons.org/publicdomain/zero/1.0/ ,
  `CC-BY-3.0` → https://creativecommons.org/licenses/by/3.0/ ,
  `CC-BY-4.0` → https://creativecommons.org/licenses/by/4.0/
  (licence string and canonical licence_url must agree exactly).
- Each item (per gate + data/acquire.py, which mirrors it) needs, at minimum:
  https `item_url`, https `evidence_url` (page proving the licence for that
  exact item), `licence` + `licence_url`, `evidence_reviewed: true` (human
  only, after opening evidence_url), 64-hex `sha256` of the file as downloaded,
  and distribution field. The gate checks fields/consistency only — it does
  NOT verify the licence applies; that is the manual step.
- Consequence for this file: `sha256` cannot be known without downloading
  (forbidden here), so every JSON below is a *template*, not an admissible
  item. Field names must be re-confirmed against `tools/manifest_gate.py`
  by the human before pasting anything into the manifest.

## Candidates found: 5 CC-BY (all Wikimedia Commons, item-level evidence)

| # | Title | Artist | Licence | Licence URL | Direct file URL (observed, metadata only) | Evidence URL (proves licence) | Notes |
|---|---|---|---|---|---|---|---|
| 1 | Dream Catcher | Kevin MacLeod | CC-BY-3.0 | https://creativecommons.org/licenses/by/3.0/ | https://upload.wikimedia.org/wikipedia/commons/6/67/Kevin_MacLeod_-_Dream_Catcher_%28cc-by%29_%28incompetech%29.ogg | https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Dream_Catcher_(cc-by)_(incompetech).ogg | Ogg, 6 min 17 s, 19.37 MB, 431 kbps. AttributionRequired=true. Commons extmetadata `Attribution` field read "Killing Time Kevin MacLeod (incompetech.filmmusic.io)" — looks like a Commons metadata copy error; human must verify correct attribution on Incompetech before admission. |
| 2 | Stay The Course | Kevin MacLeod | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/ | https://upload.wikimedia.org/wikipedia/commons/7/74/Kevin_MacLeod_-_Stay_The_Course_%28cc-by%29_%28filmmusic%29.mp3 | https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3 | MP3, 4 min 32 s, 10.38 MB, 320 kbps. AttributionRequired=true, Artist=Kevin MacLeod. |
| 3 | Pathfinder | Scott Buckley | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/ | https://upload.wikimedia.org/wikipedia/commons/1/11/Scott_Buckley_-_Pathfinder.oga | https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Pathfinder.oga | Ogg, 3 min 24 s, 4.5 MB. AttributionRequired=true. Commons flags "License review needed" — human must check licensor page (scottbuckley.com.au) linked from Commons. |
| 4 | Sleep | Scott Buckley | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/ | https://upload.wikimedia.org/wikipedia/commons/f/f8/Scott_Buckley_-_Sleep.oga | https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Sleep.oga | Ogg, 3 min 04 s, 3.56 MB. AttributionRequired=true. Same "License review needed" flag as #3. |
| 5 | Intervention | Scott Buckley | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/ | https://upload.wikimedia.org/wikipedia/commons/4/4b/Scott_Buckley_-_Intervention.oga | https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Intervention.oga | Ogg, duration/size not captured in this run — do not assume. AttributionRequired=true, Artist=Scott Buckley. Same "License review needed" flag. |

Note: these are single mixture tracks for separation testing as far as
licence is concerned; no claim is made here about stems or multitrack
availability — Commons/FMA/Musopen in this run yielded single mixture
files, not stem sets.

## Rejected / ineligible (do NOT admit as CC0)

| Title | Artist/Performer | Why rejected |
|---|---|---|
| Alte Kameraden (CC0-CH - Anker-Orchester - Alte Kameraden - Carl Teike - Anker-5387-10815.flac) | Carl Teike / Anker-Orchester | Commons extmetadata: Licence=`pd`, LicenseShortName="Public domain", Copyrighted=false, UsageTerms="Public domain" — NOT `CC0-1.0` and no CC0 licence_url. Filename prefix "CC0-CH" is not evidence. Fails allowlist as-is. Evidence checked: https://commons.wikimedia.org/wiki/File:CC0-CH_-_Anker-Orchester_-_Alte_Kameraden_-_Carl_Teike_-_Anker-5387-10815.flac |
| Defilier-Marsch (CC0-CH - Anker-Orchester - Defilier-Marsch - Carl Faust - Anker-5387-10819.flac) | Carl Faust / Anker-Orchester | Same: Licence=`pd`, "Public domain", no CC0 licence_url. Evidence checked: https://commons.wikimedia.org/wiki/File:CC0-CH_-_Anker-Orchester_-_Defilier-Marsch_-_Carl_Faust_-_Anker-5387-10819.flac |

Free Music Archive and Musopen were searched in this run but no item-level
CC0/CC-BY track with a clean, directly observable licence page was captured
before the run was cut short (FMA search page only; Commons API
rate-limited 429 on some queries). Absence here is not proof none exist.

## Exact JSON item each candidate would need (TEMPLATE — not admissible)

`sha256` is a placeholder: it must be computed from the downloaded file by
the admitting human/fetcher and cannot be filled in here. `evidence_reviewed`
must stay `false` until a human opens `evidence_url`.

```json
// Candidate 1 — TEMPLATE ONLY
{
  "title": "Dream Catcher",
  "artist": "Kevin MacLeod",
  "item_url": "https://upload.wikimedia.org/wikipedia/commons/6/67/Kevin_MacLeod_-_Dream_Catcher_%28cc-by%29_%28incompetech%29.ogg",
  "licence": "CC-BY-3.0",
  "licence_url": "https://creativecommons.org/licenses/by/3.0/",
  "evidence_url": "https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Dream_Catcher_(cc-by)_(incompetech).ogg",
  "evidence_reviewed": false,
  "sha256": "<64-hex sha256 of downloaded file — compute after download, NOT known>",
  "attribution": "Kevin MacLeod — verify exact credit at evidence_url (Commons Attribution field looks erroneous)"
}
```

```json
// Candidate 2 — TEMPLATE ONLY
{
  "title": "Stay The Course",
  "artist": "Kevin MacLeod",
  "item_url": "https://upload.wikimedia.org/wikipedia/commons/7/74/Kevin_MacLeod_-_Stay_The_Course_%28cc-by%29_%28filmmusic%29.mp3",
  "licence": "CC-BY-4.0",
  "licence_url": "https://creativecommons.org/licenses/by/4.0/",
  "evidence_url": "https://commons.wikimedia.org/wiki/File:Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3",
  "evidence_reviewed": false,
  "sha256": "<64-hex sha256 of downloaded file — compute after download, NOT known>",
  "attribution": "Kevin MacLeod"
}
```

```json
// Candidate 3 — TEMPLATE ONLY
{
  "title": "Pathfinder",
  "artist": "Scott Buckley",
  "item_url": "https://upload.wikimedia.org/wikipedia/commons/1/11/Scott_Buckley_-_Pathfinder.oga",
  "licence": "CC-BY-4.0",
  "licence_url": "https://creativecommons.org/licenses/by/4.0/",
  "evidence_url": "https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Pathfinder.oga",
  "evidence_reviewed": false,
  "sha256": "<64-hex sha256 of downloaded file — compute after download, NOT known>",
  "attribution": "Scott Buckley"
}
```

```json
// Candidate 4 — TEMPLATE ONLY
{
  "title": "Sleep",
  "artist": "Scott Buckley",
  "item_url": "https://upload.wikimedia.org/wikipedia/commons/f/f8/Scott_Buckley_-_Sleep.oga",
  "licence": "CC-BY-4.0",
  "licence_url": "https://creativecommons.org/licenses/by/4.0/",
  "evidence_url": "https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Sleep.oga",
  "evidence_reviewed": false,
  "sha256": "<64-hex sha256 of downloaded file — compute after download, NOT known>",
  "attribution": "Scott Buckley"
}
```

```json
// Candidate 5 — TEMPLATE ONLY
{
  "title": "Intervention",
  "artist": "Scott Buckley",
  "item_url": "https://upload.wikimedia.org/wikipedia/commons/4/4b/Scott_Buckley_-_Intervention.oga",
  "licence": "CC-BY-4.0",
  "licence_url": "https://creativecommons.org/licenses/by/4.0/",
  "evidence_url": "https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Intervention.oga",
  "evidence_reviewed": false,
  "sha256": "<64-hex sha256 of downloaded file — compute after download, NOT known>",
  "attribution": "Scott Buckley"
}
```

## Human checklist to close the licence gate (per candidate)

1. Open `evidence_url`; confirm the licence stated there is exactly the
   `licence`/`licence_url` above and applies to this exact file.
2. Confirm exact attribution text with the licensor (esp. candidate 1).
3. Only then download via `data/acquire.py`, compute the real 64-hex
   `sha256`, set `evidence_reviewed: true`, add to `data/manifest.json`,
   and re-run `tools/manifest_gate.py` (regenerates LICENSES.md/ATTRIBUTION.md).

No item admitted — human must review evidence_url before evidence_reviewed=true. No audio downloaded.
