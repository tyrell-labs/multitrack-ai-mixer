# R-045 independent re-verification (verification-e)

Verifier: VERIFY-R045-FINAL2 (independent re-check; no files edited except this one).
Test scale: cached files only, no downloads. Loudness measured on the cached 60.7 s full
song `docs/real-music/run/master.wav` (48 kHz stereo). Checksums on the 3 cached sources.
Nothing was run at a smaller scale because the inputs were already small.

## Verdict

**R-045 is NOT verified.** Blocker: `human_signoff` is still MISSING on all 3 manifest items
(the single blocking item). Every machine-checkable clause passed or was corrected below.
The release listening-pack README contains wrong hashes, so clause (c) is also not clean.

## Per-clause results (measured now)

1. **Loudness (master.wav, gated BS.1770 via measure.py --json)**: integrated -14.0 LUFS
   (target -14 ±1: PASS). True peak -2.07 dBTP (≤ -1 dBTP: PASS). Sample peak -2.09 dBFS.
   Duration 60.696 s, 48 kHz, 2 ch. Exit 0.

2. **Checksums (cached source files vs data/manifest.json sha256)**:
   - kevin-macleod-stay-the-course: MATCH
   - scott-buckley-pathfinder: MATCH
   - clavier-music-relaxing-piano-351844: MATCH

3. **Licence text vs docs/real-music/licence-texts.txt**: each manifest `licence_text` occurs
   exactly once in the file (exact substring, so byte-equal to the text in the file).
   - Clavier (section 1): YES
   - MacLeod (section 2): YES
   - Buckley (section 3): YES
   The licence-text defect from verification-d is fixed.

4. **Gate** `python3 tools/manifest_gate.py --validate-only --check-files`: exit 0.
   Output: "ok: 3 item(s) valid; Evidence inspection remains manual ... A human must review
   evidence_url and confirm the licence applies before evidence_reviewed=true."
   The gate itself does not check human sign-off.

5. **Listening pack**
   - `release/real-music-listening/` contains only `README.md` (22 lines). No WAV files.
   - The README is a pointer. It says the WAVs are not copied because the pack is ~56 MB
     (over the 10 MB threshold) and the real files live in `docs/real-music/listening-pack/`.
   - `docs/real-music/listening-pack/` exists, with 5 WAVs.
   - **Hash mismatches between README and disk:**
     - `before-input.wav`: README `0c3527b8…d9f0`; disk `a15b26b3…f093`. MISMATCH.
     - `after-master.wav`: README `906ed023bb125d54679bcf04406999088b66cae0be9b24564be3f31bfcc85`
       (61 chars, malformed); disk `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf`.
       MISMATCH and malformed.
     - `after-master-gated-bs1770.wav`: README `ad4a0f5d…8ee9f` (64 chars); disk
       `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f`. MATCH.
     - `after-master-target-m16.wav`: README `f95ebb54…` (64 chars); disk
       `f95ebb5481e27050351442cb3d20fb140d3b4a6915f96719de9e20674af6d27a`. MATCH.
     - `after-master-target-noclip.wav`: README lists `e097baade249a70453c7a79dfb6ef8b5b3a930e930a23bb64ec34774d1cc`
       (60 chars, malformed). **This file is not in docs/real-music/listening-pack/**, so
       it cannot be checked. ABSENT.
   - **Extra finding:** `docs/real-music/listening-pack/before-master-ungated.wav` has the
     same sha256 as `after-master.wav` (`906ed023…`). The "before (ungated)" file the report
     cites at -11.61 LUFS is therefore identical to the post-master file. I did not measure it
     (not in the requested checks), so the -11.61 figure is not re-confirmed here.

6. **Reviewer / sign-off**
   - `human_signoff` on all 3 items: "MISSING: no human name/date sign-off exists in the repo;
     the review is by an agent only. A human must still review evidence_url and confirm the
     licence applies before this counts as human reviewer evidence." Reviewer field:
     "agent: commons-fix run (build agent; no human sign-off recorded)". **Expected MISSING: confirmed.**
   - The failure is recorded in `docs/real-music/real-music-report.md` line 42 (root cause:
     ungated engine loudness, -11.61 LUFS for target -14) and line 54 (table row
     "before (ungated engine) `listening-pack/before-master-ungated.wav`", LUFS fail). It is
     also in `docs/real-music/verification.md` and `verification-c.md`. It is logged in
     `requirements/changes.jsonl` as the R-045 status change done→in_progress (2026-12-07).

## Not checked / limits
- Did not measure `before-master-ungated.wav` or `after-master-target-noclip.wav` (not in the requested checks; the latter is absent).
- Did not review evidence_url content or licence applicability (a human step, per the gate).
- No network access used; no downloads.
- Not able to confirm the source sizes (~56 MB total) beyond the README claim.

## Required actions before R-045 can be claimed
1. A human signs off `human_signoff` on all 3 items (the blocker).
2. Fix `release/real-music-listening/README.md`: correct `before-input.wav` (a15b26b3…f093) and
   `after-master.wav` (906ed023…cdebf) hashes, fix the two malformed hashes, and either add
   `after-master-target-noclip.wav` to the pack or drop it from the table.
3. Resolve the duplicate: `before-master-ungated.wav` is identical to `after-master.wav`, so the
   "before (ungated)" evidence is not a distinct file.
