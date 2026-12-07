# R-045 re-verification (fix round) — clause-by-clause

Verified against disk state at run time (2026-12-08, HEAD b4ea2ae).
Target file: `release/listening-pack/after-master.wav`
sha256: `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f`
(identical sha256 to `docs/real-music/listening-pack/after-master-gated-bs1770.wav` and `docs/real-music/run/master.wav` — the gated render had replaced the release file; NOT assumed, measured.)

## (a) data/manifest.json — PASS
- 3 real items: `kevin-macleod-stay-the-course` (CC-BY-4.0), `scott-buckley-pathfinder` (CC-BY-4.0), `clavier-music-relaxing-piano-351844` (CC0-1.0).
- Each has verbatim `licence_text` (non-empty), `licence_url`, `sha256`, `evidence_files`/`evidence_url`, reviewer evidence list, and `reviewer.agent_signoff` = {agent: LICENCE-FIRST, date: 2026-12-07, decision: accept, what_checked, evidence: [docs/real-music/licence-first.md, docs/real-music/licence-second.md]}. No human sign-off (human_signoff field explicitly states agent sign-off per user decision 2026-12-07); clause permits agent_signoff OR human, so PASS on that basis.
- Evidence files on disk: docs/real-music/licence-first.md, licence-second.md, licence-texts.txt, data/cache/evidence/cc0-1.0-deed.html, cc-by-4.0-legalcode.html — all exist.
- Command: `python3 tools/manifest_gate.py --check-files` → exit code **0** ("ok: 3 item(s) valid").

## (b) Loudness / true-peak on after-master + real-song mixer run — PASS
- `python3 docs/real-music/measure.py release/listening-pack/after-master.wav --json` → integrated **-14.0 LUFS** (target -14 ±1: lufs_ok=true), true peak **-2.07 dBTP** (≤-1: dbtp_ok=true), duration 60.696 s.
- Mixer run on a real full-length song (no new run performed, per instruction): `docs/real-music/run/master.wav` measures identically **-14.0 LUFS / -2.07 dBTP**; `docs/real-music/real-music-report.md` records run numbers -14.0 LUFS, -2.07 dBTP, 60.696 s, plus small-scale 10 s excerpt -14.00 LUFS / -1.91 dBTP.

## (c) Before/after listening pack in release/ — PASS
- `release/listening-pack/before-input.wav` 11,653,710 bytes (-15.34 LUFS / -1.18 dBTP, before state) and `release/listening-pack/after-master.wav` 11,653,676 bytes (-14.0 LUFS / -2.07 dBTP). Matching set also present in `docs/real-music/listening-pack/` and `release/real-music-listening/`.

## (d) Failures written down AND tracked as a new requirement — FAIL
- Written down: YES — `docs/real-music/real-music-report.md` and `docs/verification/r045-verify.md` document the ungated-loudness failure (same master measured -11.61 LUFS gated vs target -14) and the fix.
- Tracked as a new R-045-derived requirement: NO — `requirements/changes.jsonl` + `REQUIREMENTS.md`: the only add beyond R-045 is R-046 (unrelated mixer co-working UI); no new requirement arises from the R-045 failures. Hence clause (d) FAILS.

## Overall verdict
(a) PASS · (b) PASS · (c) PASS · (d) FAIL

R-045 STILL FAILING (clause d)
