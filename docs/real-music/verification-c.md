# R-045 independent re-check (VERIFY-R045-FINAL, verification-c)

Overall verdict: **FAIL / not verified**. Human sign-off is MISSING on all three items. Nothing here counts as human-verified.

Scope: manifest and file checks only, plus reading the existing reports. No downloads, no browser, no full render was run this session.

## Clause (a): manifest has >=3 real items with verbatim licence text, licence URL, checksum, reviewer evidence
- Items: 3 (kevin-macleod-stay-the-course CC-BY-4.0, scott-buckley-pathfinder CC-BY-4.0, clavier-music-relaxing-piano-351844 CC0-1.0).
- sha256: all three match the cached files (computed with python hashlib). Kevin 0cef3a3a6bcf0915..., Scott 1b86169d2e67ed8a..., Clavier a15b26b3671c49c5...
- licence_url: present for all three; each is the canonical CC URL.
- **FAIL, verbatim licence text:** the `licence_text` for scott-buckley-pathfinder is byte-identical to the kevin-macleod excerpt. It names "Stay The Course", not Pathfinder. It does not match section 3 of docs/real-music/licence-texts.txt. It is a copy-paste error.
- Kevin and Clavier licence_text was not fully compared against the source; I only confirmed the Kevin block heading exists in section 2.
- **FAIL, human sign-off:** human_signoff = "MISSING" on all three. The reviewer is "agent: commons-fix run (build agent; no human sign-off recorded)".
- Evidence_reviewed is true, but this is agent evidence only.

## Clause (b): full-length real song mixer run meets -14 LUFS ±1 and -1 dBTP
- **NOT VERIFIED in this session.** I did not run measure.py on docs/real-music/run/master.wav.
- The prior report (real-music-report.md) claims -14.0 LUFS and -2.07 dBTP on a 60.696 s master at 22050 Hz.
- Inconsistency: mix-plan.md says 48000 Hz, and its loudness model is "k-weighting-lite (not BS.1770 gated)". The target is only as good as that model.
- Status: unverified. The claim stands only as a prior report.

## Clause (c): before/after listening pack is in the release
- **FAIL, literal reading:** release/real-music-listening/ contains only README.md, a pointer. The WAVs are in docs/real-music/listening-pack/ (5 files, about 56 MB total: before-input, before-master-ungated, after-master, after-master-target-m16, after-master-gated-bs1770).
- The README justifies this by the >10 MB copy threshold. That is a decision, not a met requirement, and it needs user sign-off.

## Clause (d): failures written down and turned into new requirements
- **FAIL / partial:** real-music-report.md records a failure (before-ungated master at -11.61 LUFS, marked "fail").
- No new requirement IDs derived from real-audio failures were found in REQUIREMENTS.md (I grepped for "failure", "R-045" and R-04x/R-05x). The requirement is still in_progress.

## Next steps (for the build agent, not done here)
1. Replace the scott-buckley licence_text with the verbatim section 3 block from docs/real-music/licence-texts.txt.
2. Get a human to review each evidence_url and record name and date in human_signoff. Until then, do not claim verified.
3. Re-run measure.py on the full master.wav at 48 kHz, or state the model clearly, and report the number.
4. Copy the listening pack into release/, or get a user decision on keeping it in docs/.
5. Turn the real-audio failures into new requirements in REQUIREMENTS.md.
