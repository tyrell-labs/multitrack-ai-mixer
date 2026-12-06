# Phase 1 — ONE exact small recording (R-011/R-013, partial→verified metadata)

Status: ONE metadata record inspected via Wikimedia Commons API. Zero audio downloaded.
Do NOT set evidence_reviewed, do NOT modify data/manifest.json, no hash claimed (not measured).

## Verified candidate (single file)
- Title: `A-1 Mr Son - 216 - Short Sweet.ogg` — “Short & Sweet by A-1 Mr. Son”
- Evidence URL: https://commons.wikimedia.org/wiki/File:A-1_Mr_Son_-_216_-_Short_Sweet.ogg
- Direct media URL: https://upload.wikimedia.org/wikipedia/commons/d/da/A-1_Mr_Son_-_216_-_Short_Sweet.ogg
- Author (Artist field): A-1 Mr. Son; DateTimeOriginal: 2015-02-12; Credit: “Short & Sweet by A-1 Mr. Son”
- Licence (file-level, from Commons extmetadata): CC0 — LicenseShortName=CC0, UsageTerms=“Creative Commons Zero, Public Domain Dedication”, LicenseUrl=http://creativecommons.org/publicdomain/zero/1.0/deed.en, License template=cc0, AttributionRequired=false. Manifest allowlist mapping: CC0-1.0.
- MIME/size/duration (API imageinfo): application/ogg, 193,206 bytes (~0.18 MiB, well under 1 MiB), 10.37 s.
- Categories in metadata: CC-Zero | License review needed (audio) | MicroSong Entries by microSong Challenge (album)
- Composition: file-page CC0 declaration is by the uploader/author for this recording. No separate composition provenance was inspected; category “License review needed (audio)” signals a human should confirm recording+composition rights before evidence_reviewed=true. No third-party samples/composition claims were verified here.
- Clean stems: NONE identified. Extmetadata lists only the single mixed track; no stem files are referenced for this file. Treat as a single-stem/render test item only, not a multitrack/stem source.
- Alternatives inspected and rejected on size only (same CC0/microSong family, metadata only): Loyalty Freak 08 Yippee 3,124,555 B; 07 Sweat Time 2,743,082 B; 09 Hello Michael 4,498,389 B; 04 Hello Regan 7,707,462 B — all >1 MiB preference / up to >5 MiB cap, so not chosen.

## Gate compatibility
Allowlist in tools/manifest_gate.py / LICENSES.md includes CC0-1.0, so licence string is compatible IF a human reviews evidence_url. That review has NOT been done here.

## Test scale
One metadata record; no full dataset; no audio download, no hash.

## Next step for builder/human
Human opens evidence_url, confirms CC0 covers recording+composition (incl. “License review needed”), then may add manifest item with fetched size/hash measured after download. Until then: fail-closed, exclude.
