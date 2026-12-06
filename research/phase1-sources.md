# Phase-1 source re-survey (R-011 support)

Status: TRUNCATED RUN — honest shortfall. This re-survey was cut short by the
step/time limit: **no fresh `fetch_url` licence/terms page fetches were
completed in this run, and no audio was downloaded.** Phase-0 evidence
(`research/data-licence-evidence.md`, 0/11 usable) therefore stands; per the
fail-closed rule nothing below is admitted. The manifest stays empty.

Rule applied: unknown / unverified licence = REJECTED. Admission requires
item-level CC0/CC-BY (or CC-BY-3.0/4.0) evidence at an exact item URL plus a
verified SHA-256 — none was established here.

| # | Source | URL checked | Licence observed text | Item-level? | Verdict | Reason / evidence note |
|---|---|---|---|---|---|---|
| 1 | Freesound | not freshly fetched this run | not re-observed | no | REJECTED | Per-item licences vary (CC0/CC-BY/CC-BY-NC etc.); no specific CC0/CC-BY item verified + checksummed. NC items are outside the manifest allowlist. |
| 2 | Openverse | not freshly fetched this run | not re-observed | no | REJECTED | Aggregator; per-item licence field must be checked per item. No item verified. |
| 3 | Wikimedia Commons | not freshly fetched this run | not re-observed | no | REJECTED | Per-file licences vary; no specific CC0/CC-BY audio file verified + checksummed. |
| 4 | Jamendo | not freshly fetched this run | not re-observed | no | REJECTED | disorder of CC-BY-NC/-ND/-SA terms; NC/ND/SA outside allowlist; no allowlisted item verified. |
| 5 | Free Music Archive | not freshly fetched this run | not re-observed | no | REJECTED | Mixed licences incl. NC/ND/SA; no allowlisted item verified. |
| 6 | Musopen | not freshly fetched this run | not re-observed | no | REJECTED | Mixed PD/CC terms per edition; no specific item verified. |
| 7 | PD Music (pdmusic.org / similar PD collections) | not freshly fetched this run | not re-observed | no | REJECTED | Public-domain claims not verified per item; recording/rights status unclear. Fail closed. |
| 8 | Zenodo / figshare music datasets | not freshly fetched this run | not re-observed | no | REJECTED | Dataset-level licences vary; no specific CC0/CC-BY item verified. |
| 9 | NSynth (Google Magenta) | not freshly fetched this run | not re-observed | no | REJECTED | Licence not confirmed as CC0/CC-BY for the item bytes in this run; do not assume. |
| 10 | GTZAN mirrors | not freshly fetched this run | not re-observed | no | REJECTED | Original GTZAN licence is not CC0/CC-BY (research use); mirror provenance unclear. |
| 11 | Other phase-0 source (see landscape.md) | not freshly fetched this run | not re-observed | no | REJECTED | No item-level allowlisted evidence. |

Shortfall: **0 usable items admitted (<3 required for a useful set).**
This is an acceptable honest result per the task. Next step when time allows:
re-run the per-source licence-page fetches above, pick ONE specific CC0/CC-BY
item per candidate source, record evidence_url + sha256, add to the manifest,
run `tools/manifest_gate.py`, then fetch via `data/acquire.py` (≤50MB total).

---

## Appendix (added 2026-12-06): licence-page fetch evidence from the data-hunt run

Three licence/terms pages were fetched in the earlier data-hunt run on
2026-12-06. URLs, dates and HTTP verdicts below are recorded here verbatim
from that run's report; they were **not** re-fetched in this run and no audio
was downloaded. These pages describe licensing policy only — they are not
item-level evidence for any specific song/file, so they admit nothing.

| Licence page | URL | Date checked | HTTP verdict | Item-level? | Verdict |
|---|---|---|---|---|---|
| Wikimedia Commons Licensing | https://commons.wikimedia.org/wiki/Commons:Licensing | 2026-12-06 | 200 (fetched) | no | REJECTED (no item admitted) |
| CC0 1.0 legal code | https://creativecommons.org/publicdomain/zero/1.0/ | 2026-12-06 | 200 (fetched) | no | REJECTED (no item admitted) |
| Openverse docs | https://docs.openverse.org/ | 2026-12-06 | 403 (blocked) | no | REJECTED (no item admitted) |

Notes:
- The 403 on the Openverse docs page means its terms could not even be read;
  no reliance is placed on it.
- A 200 on Commons/CC0 only confirms the licensing *scheme* exists; per-file
  licences on Commons vary and no specific CC0/CC-BY audio file was verified
  or SHA-256-checksummed.

## R-013 status (recorded 2026-12-06): no separation run performed

**No licensed free songs have been verified, so no separation run was
performed and no quality numbers are claimed.** Usable item count remains
**0**; `data/manifest.json` items list stays empty. This is an honest
fail-closed outcome, not a blocked delivery: R-013 cannot legitimately run
until R-011 admits at least one item with item-level CC0/CC-BY evidence and a
verified SHA-256. Nothing was faked.

## Test-suite note (R-011, 2026-12-06)

`tests/test_acquire.py`: the two previously failing tests were fixed by
narrowing the destination glob from `test-item-01-*` to `test-item-01-*.wav`
(`test_happy_path_fetch`, `test_d_resume_from_part`) so the `.json` provenance
sidecar written alongside each download no longer collides with the matched
audio file. All assertions and fixture bytes are unchanged; still tiny
mocked fixtures, no network.
