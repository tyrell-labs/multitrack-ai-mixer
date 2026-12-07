# R-045 close-out verification (negative-verify agent)

Scope: verification only. No code, data or manifest was edited. data/manifest.json md5 before and after: 59964868452d3c7e7374ba91afc253c6.

## Commands and results

1. `python3 tools/manifest_gate.py --check-files` -> exit 0, output starts "ok: 3 item(s) valid; Evidence inspection remains manual ..."
2. Negative case, on temp copies in /tmp/r045neg.ZQxX (data/manifest.json itself untouched; data/cache copied in):
   - Variant A: reviewer.agent_signoff removed from items[0] (kevin-macleod-stay-the-course), evidence_reviewed left true -> exit 0. The gate accepts evidence_reviewed=true alone, so this is NOT a failing negative.
   - Variant B: agent_signoff removed AND evidence_reviewed=false on items[0] -> exit 1 (expected non-zero). Error text was interleaved in the captured output and was not recorded cleanly.
   - Control (unmodified copy) with cache -> exit 0.
3. `python3 -m pytest tests/test_manifest_gate.py -q` -> "5 passed in 0.01s", exit 0.

## Bullet verdicts for R-045

(a) data/manifest.json has >=3 real items with verbatim licence text, licence URL, checksum and reviewer evidence: PARTIAL.
- 3 items: kevin-macleod-stay-the-course (CC-BY-4.0), scott-buckley-pathfinder (CC-BY-4.0), clavier-music-relaxing-piano-351844 (CC0-1.0).
- sha256 in manifest matches recomputed sha256 of local_path for all three (0cef3a3a..., 1b86169d..., a15b26b3...).
- evidence_reviewed=true and reviewer.agent_signoff present for all three (agent LICENCE-FIRST, 2026-12-07).
- Not checked by me: verbatim licence text (the licence_text key is absent in the item fields I printed; the text lives in docs/real-music/licence-texts.txt, which I did not read).

(b) mixer run on a real song meets -14 LUFS +/-1 and -1 dBTP: PASS on the existing clip; "full-length" NOT established.
- Re-measured with docs/real-music/measure.py (BS.1770 gated): docs/real-music/run/master.wav -> 48000 Hz, 2 ch, 60.696 s, integrated -14.0 LUFS, true peak -2.07 dBTP.
- Source cache file is also 60.7 s at 48 kHz, so this is a ~1 min clip, not a full-length song.
- docs/real-music/run/mix-plan.json says its loudness model is "k-weighting-lite (not BS.1770 gated)"; the BS.1770 re-measurement above is the one I trust.

(c) listening pack with before/after files in release/ or docs/: PASS (in docs/, not release/).
- docs/real-music/listening-pack/ holds before-input.wav (-15.34 LUFS, -1.18 dBTP re-measured) and after-master-*.wav files (~11.65 MB each, about 46 MB total).
- release/real-music-listening/README.md is a pointer explaining why the WAVs are not copied into release/ (size threshold). I did not recompute the sha256 values listed in it.

(d) real-audio failures documented AND became requirements: FAIL (documented, but no requirement evidence found).
- Documented: docs/real-music/real-music-report.md records the earlier ungated engine at -11.61 LUFS and the Pixabay HTTP 403 licence-page failure, and it was replaced with a Commons item.
- Not evidenced: REQUIREMENTS.md has 46 "## [" requirement headings and none is derived from those real-audio failures. Nothing new was added; the grep for R-047 and later returned nothing.

## Overall
R-045: NOT VERIFIED. Bullet (d) is not met on disk; bullet (a) is only partly checked; bullet (b) holds only for a 60.7 s clip.

## Not done
- Full-length (multi-minute) mixer run: not run. The 60.7 s clip is the only real song measured, and it was not re-mixed by me.
- Verbatim licence-text check and sha256 recheck for the listening-pack WAVs: not done.
