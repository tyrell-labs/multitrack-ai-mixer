# R-045 second verification (VERIFY-R045-2) — manifest clause (a) and release pack clause (c)

Scope of this file only: close the two gaps left by `docs/real-music/verification.md`.
Clause (b) (measured **-14.0 LUFS, -2.07 dBTP** on the 60.7 s Clavier song) already passed
and clause (d) is met — neither was redone. No audio was rendered, nothing was downloaded.

## Method

- Read `data/manifest.json` with Python `json.load(open(..., encoding='utf-8'))`
  (the first checker failed on a `UnicodeDecodeError`; as UTF-8 it parses cleanly).
- Recomputed SHA-256 of each cached file the manifest points to with Python `hashlib.sha256`
  and compared against the manifest `sha256` field.
- Listed `docs/real-music/listening-pack/` with stdlib `wave` (size + duration) and
  `hashlib.sha256`.
- Copied the measured before/after pair into the **new** directory `release/listening-pack/`,
  then re-hashed both copies and confirmed copied hash == source hash.
- Inspected each manifest item's `licence_text` but did **not** re-fetch or re-read the
  external evidence pages; evidence_url content itself was not re-verified here.

## (a) Manifest clause — per-item fields

Manifest: `version: 1`, `policy` states the allowlist (CC0/CC-BY only) and that a
named-agent sign-off at `reviewer.agent_signoff` (LICENCE-FIRST, 2026-12-07) is accepted
**instead of human sign-off** for these CC0-1.0 / CC-BY-4.0 items only, with human
sign-off evidence still required for any PAID/NC/GPL/unknown item; references
`data/cache/evidence/cc0-1.0-deed.html` and `cc-by-4.0-legalcode.html`.

| Item id / title | Verbatim licence text present? | licence_url present? | Checksum present? | Reviewer evidence present? |
|---|---|---|---|---|
| `kevin-macleod-stay-the-course` — "Stay The Course" (MP3) | yes — field `licence_text` (~660 chars), begins: `"2. Kevin MacLeod - \"Stay The Course\" (MP3)\n   Licence: CC-BY-4.0 (Creative Commons Attribution 4.0 International)\n   Licence text: https://creativecommons.org/licenses/by/4.0/legalcode\n   Source: http…"`; required attribution recorded: credit `"Kevin MacLeod (incompetech.com)"`, licence CC-BY 4.0 | yes — `licence_id: "CC-BY-4.0"`, `licence_url: "https://creativecommons.org/licenses/by/4.0/"` | yes — `sha256: "0cef3a3a…c58aa24fe"` (see checksum table) | yes — `evidence_reviewed: true`; `reviewer.reviewer: "agent: commons-fix run (build agent; no human sign-off recorded)"`, `reviewer.date: "2026-12-07"`, `reviewer.human_signoff` records the agent-signoff decision / no-human-signoff status; `reviewer.agent_signoff.agent: "LICENCE-FIRST"`, `decision: "accept"`, `date: "2026-12-07"`, `what_checked` describes opening each `evidence_url` and confirming licence_id/licence_url |
| `scott-buckley-pathfinder` — "Pathfinder" (OGA) | yes — field `licence_text` (~640 chars), begins: `"3. Scott Buckley - \"Pathfinder\" (OGA)\n   Licence: CC-BY-4.0 (Creative Commons Attribution 4.0 International)\n   Licence text: https://creativecommons.org/licenses/by/4.0/legalcode\n   Source: https://w…"`; attribution: `"Scott Buckley (scottbuckley.com.au)"`, licence CC-BY 4.0 | yes — `licence_id: "CC-BY-4.0"`, `licence_url: "https://creativecommons.org/licenses/by/4.0/"` | yes — `sha256: "1b86169d…ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822"` | yes — same reviewer structure as above (`evidence_reviewed: true`, reviewer/agent_signoff LICENCE-FIRST 2026-12-07 accept, human_signoff = agent-signoff note) |
| `clavier-music-relaxing-piano-351844` — "Relaxing piano music 351844" (WAV, 48 kHz stereo, 60.696 s) | yes — field `licence_text` (~690 chars), begins: `"1. Clavier Music - \"Relaxing piano music 351844\" (WAV, 48 kHz stereo, 60.696 s)\n   Licence: CC0-1.0 (Creative Commons Zero v1.0 Universal)\n   Licence URL: https://creativecommons.org/publicdomain/zero…"`; ends with a note that the evidence page `evidence_url` was actually fetched and read on 2026-12-07 and the manifest gate passes | yes — `licence_id: "CC0-1.0"`, `licence_url: "https://creativecommons.org/publicdomain/zero/1.0/"` | yes — `sha256: "a15b26b3…151f38f093"` | yes — same reviewer structure as above (`evidence_reviewed: true`, reviewer/agent_signoff LICENCE-FIRST 2026-12-07 accept, human_signoff = agent-signoff note) |

### Checksum recomputation (manifest vs cached file)

| Item | `local_path` | Manifest `sha256` | Recomputed `hashlib.sha256` | Match? |
|---|---|---|---|---|
| `kevin-macleod-stay-the-course` | `data/cache/kevin-macleod-stay-the-course.mp3` | `0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe` | `0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe` | **match** |
| `scott-buckley-pathfinder` | `data/cache/scott-buckley-pathfinder.oga` | `1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822` | `1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822` | **match** |
| `clavier-music-relaxing-piano-351844` | `data/cache/clavier-music-relaxing-piano-351844-Relaxing-piano-music-351844.wav` | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` | **match** |

All 3 of 3 checksums match. (A second, byte-identical copy of the Clavier WAV also
exists in `data/cache/` under a `…-commons-…` name; it was not referenced by the
manifest and was not checked.)

### Honest limits on (a)

- The manifest records **agent** sign-off (LICENCE-FIRST, 2026-12-07, decision `accept`),
  **not human** sign-off. `reviewer.human_signoff` explicitly says there is no human
  sign-off and cites the user decision 2026-12-07 "agents sign". Whether that policy
  substitution satisfies "reviewer evidence" is an evaluator judgement; the evidence
  *fields* are present and their contents are as quoted above.
- `evidence_url` values are Commons file pages recorded in the manifest; this check did
  not re-fetch them, so it confirms the URLs are present and internally consistent
  with `licence_id`/`licence_url`, not that the live pages still state those licences.
- The fetched evidence HTML files (`data/cache/evidence/cc0-1.0-deed.html`,
  `cc-by-4.0-legalcode.html`) exist in the cache but were listed, not parsed, here.

## (c) Listening pack in the release — what was copied

Source pack `docs/real-music/listening-pack/` contains 4 WAVs (stdlib `wave`):

| File | Size (bytes) | Duration / format | SHA-256 |
|---|---|---|---|
| `before-input.wav` | 11,653,710 | 60.696 s, 48000 Hz, 2 ch, 16 bit | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` |
| `after-master.wav` | 11,653,676 | 60.696 s, 48000 Hz, 2 ch, 16 bit | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` |
| `after-master-target-m16.wav` | 11,653,676 | 60.696 s, 48000 Hz, 2 ch, 16 bit | `f95ebb5481e27050351442cb3d20fb140d3b4a6915f96719de9e20674af6d27a` |
| `after-master-gated-bs1770.wav` | 11,653,676 | 60.696 s, 48000 Hz, 2 ch, 16 bit | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |

The `before-input.wav` hash equals the Clavier manifest `sha256`, confirming it is the
input of the measured 60.696 s song. `after-master.wav` is the master from the
clause-(b) measurement.

### Copies made into the new `release/listening-pack/` (measured pair only)

| File copied | Source SHA-256 | Release SHA-256 | Size (bytes) | Duration | Hash equal? |
|---|---|---|---|---|---|
| `docs/real-music/listening-pack/before-input.wav` → `release/listening-pack/before-input.wav` | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` | 11,653,710 | 60.696 s | **yes** |
| `docs/real-music/listening-pack/after-master.wav` → `release/listening-pack/after-master.wav` | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` | 11,653,676 | 60.696 s | **yes** |

The release pack is deliberately lean: only the before/after pair for the real song
actually measured was copied. The two alternate masters
(`after-master-target-m16.wav`, `after-master-gated-bs1770.wav`) remain only in
`docs/real-music/listening-pack/`; this copy does not remove or alter them.
A pre-existing `release/real-music-listening/` README already pointed at the docs
pack — the new `release/listening-pack/` directory now holds the wavs themselves.
No file outside `release/listening-pack/` and this `verification2.md` was created
or modified by this check (in particular `data/manifest.json` and
`release/SUMMARY.md` were only read).

## Final per-clause verdict (R-045)

- **(a) Manifest clause: met on the evidence seen, with the stated caveat.** All 3
  items carry verbatim `licence_text`, `licence_url` (+ `licence_id`), a `sha256`
  checksum that recomputes exactly from the cached file, and reviewer evidence fields
  (`evidence_reviewed: true`, `reviewer.agent_signoff` LICENCE-FIRST 2026-12-07
  `accept`). Caveat: the sign-off is agent, not human, per the recorded user decision;
  accepting that substitution is for the evaluator. External `evidence_url` pages were
  not re-fetched in this check.
- **(b) Measured-loudness clause: already passed** in `verification.md`
  (−14.0 LUFS, −2.07 dBTP on the 60.696 s Clavier song); not redone here.
- **(c) Release listening-pack clause: met.** `release/listening-pack/before-input.wav`
  and `release/listening-pack/after-master.wav` are present in the release, and both
  copies are hash-identical to their `docs/real-music/listening-pack/` sources
  (table above). The full 4-file set remains in docs.
- **(d): already met** per the first verification; not redone.

Overall R-045 is **not claimed as verified here** — that judgement belongs to the
evaluator, who must decide on the agent-vs-human sign-off caveat in (a).
