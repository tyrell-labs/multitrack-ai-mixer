# R-045 verification (VERIFY-R045, independent) — Real music from the internet

Scope: R-045 ONLY, per its exact done-when in REQUIREMENTS.md. No code, mixer/, tests/, release/ assets, data/ or other files edited. Only this file written. No new `mixer run` executed (see scale).

## Scale / method
- Test scale: re-measurement only, ONE real song already rendered: Clavier Music "Relaxing piano music 351844", 48 kHz stereo, 60.696 s, 11,653,710 bytes in `data/cache/`. No bulk re-runs, no downloads.
- Script reused: `python3 docs/real-music/measure.py <wav> --json` (BS.1770 gated LUFS + 4x-oversampled true peak). Hashes recomputed with `hashlib.sha256` / `sha256sum`.
- Commands run: manifest JSON parse + sha256 recompute per item; `python3 tools/manifest_gate.py --check-files` (exit 0, "ok: manifest valid, 3 allowlist items"); `measure.py` on each listening-pack/run/release WAV listed below; `ls -R release/ docs/real-music/listening-pack/ docs/real-music/run/ data/cache/`.

## Clause (1) — manifest: at least 3 real items with verbatim licence text, licence URL, checksum, reviewer evidence — PASS (under agent-sign policy)
`data/manifest.json`: version 1, top keys `version, policy, items`; **3 items**, each checked field-by-field (none is placeholder/TODO):

| # | id | licence_id / licence_url | licence_text | sha256 (manifest = recomputed file) | reviewer evidence |
|---|---|---|---|---|---|
| 1 | `kevin-macleod-stay-the-course` | CC-BY-4.0 / https://creativecommons.org/licenses/by/4.0/ | len 335, verbatim §2 block from `docs/real-music/licence-texts.txt` ("2. Kevin MacLeod - Stay The Course…") | `0cef3a3a…c58aa24fe` MATCH, 10,884,791 B | `reviewer.agent_signoff` present, evidence=[`docs/real-music/licence-first.md`, `licence-second.md`, `licence-texts.txt`] |
| 2 | `scott-buckley-pathfinder` | CC-BY-4.0 / https://creativecommons.org/licenses/by/4.0/ | len 329, verbatim §3 block (Scott Buckley / "Pathfinder"; fixed — was Kevin's text) | `1b86169d…5fd822` MATCH | `reviewer.agent_signoff` present, same evidence set |
| 3 | `clavier-music-relaxing-piano-351844` | CC0-1.0 / https://creativecommons.org/publicdomain/zero/1.0/ | len 1908, verbatim §1 block (Clavier / CC0 deed) | `a15b26b3…f093` MATCH, 11,653,710 B | `reviewer.agent_signoff` present, same evidence set |

All 3: `evidence_url` present (Commons/deeds pages, fetched 2026-12-07), `local_path` exists in `data/cache/`, `evidence_reviewed` + `reviewer` non-trivial. Caveat (not a fail under current policy): `reviewer.human_signoff` is literally `"MISSING: no human name/date sign-off exists…"` on all 3; DECISIONS.md LICENCE-FIRST (2026-12-07, user "agents sign") + manifest `policy` accept named-agent sign-off for CC0/CC-BY only, and the gate passes. If a human sign-off is later required, this clause re-opens.

## Clause (2) — mixer run on a real full-length song meets -14 LUFS (±1) and -1 dBTP — FAIL as shipped; PASS only for the gated derivative
Re-measured from the actual WAVs (not from report text):

| file | LUFS | dBTP | verdict vs -14±1 / ≤-1 |
|---|---|---|---|
| `docs/real-music/listening-pack/after-master.wav` (= `release/listening-pack/after-master.wav`, sha256 `906ed023…cdebf`) — the ungated engine master | **-11.61** | **-2.06** | **LUFS FAIL** (2.39 LU over), TP pass |
| `docs/real-music/listening-pack/after-master-gated-bs1770.wav` (= `docs/real-music/run/master.wav`, sha256 `ad4a0f5d…ee9f`) — gated re-render | **-14.0** | **-2.07** | pass / pass |
| `docs/real-music/listening-pack/after-master-target-m16.wav` (sha256 `f95ebb54…27a`) | -13.6 | -2.08 | pass / pass |
| `before-input.wav` (input, sha256 `a15b26b3…f093`) | -15.34 | -1.18 | n/a (input) |

Duration all 60.696 s, 48 kHz stereo. So a render of this song at target exists and passes, but the primary `after-master.wav` actually shipped in `release/` does **not** meet -14 LUFS. The done-when speaks of the mixer run's output; on the shipped output it fails. No fresh `mixer run` was done in this verification (per "once only / re-measure existing evidence" instruction and time limit), so I cannot claim a new native mixer run passes.

## Clause (3) — listening pack with before/after files for the real songs in release/ — PASS (existence), with caveats
Actual files under `release/`:
- `release/listening-pack/before-input.wav` (sha256 `a15b26b3…f093`, = manifest Clavier file)
- `release/listening-pack/after-master.wav` (sha256 `906ed023…cdebf`, -11.61 LUFS per above)
- `release/real-music-listening/README.md` only — a pointer README, **no WAVs** (states pack ~46 MB exceeds 10 MB copy threshold; real files in `docs/real-music/listening-pack/`: `before-input.wav`, `after-master.wav`, `after-master-gated-bs1770.wav`, `after-master-target-m16.wav`).
Caveats: the version of the master that passes LUFS (gated) is **not** in `release/`; the shipped `after-master.wav` fails LUFS (clause 2). Prior verifiers also found malformed/mismatched hashes in that pointer README and a duplicate `before-master-ungated.wav` (= `after-master.wav`) — that duplicate is no longer present in the current listing.

## Clause (4) — failures on real audio written down AND became new requirements — FAIL (second half missing)
- Written down: YES — `docs/real-music/real-music-report.md` (root cause: ungated engine loudness, -11.61 LUFS vs -14 target), `docs/real-music/verification.md`, `verification2.md`, `verification-d.md`, `verification-e.md`, `docs/r045-recheck-195.md`; `requirements/changes.jsonl` records R-045 demotion done→in_progress (2026-12-07).
- Became new requirements: **NO evidence found** — grep of REQUIREMENTS.md / DECISIONS.md for R-045/real-music failures shows no new R-nnn created from these failures (no requirement traces the ungated-loudness or loudness-model failure). The failure is documented but did not spawn a tracked requirement.

## Overall
R-045 is **NOT verified**. Precise blockers for a fix task: (a) clause 2 — make the shipped/native master meet -14 LUFS ±1 (fix ungated loudness so `release/listening-pack/after-master.wav` passes, or ship the gated render as the master), then re-measure; (b) clause 4 — add a new requirement (or explicit changes.jsonl entry) tracking the real-audio loudness failure. Clauses 1 and 3 pass as above (clause 1 under the agent-sign policy; human sign-off still absent).
