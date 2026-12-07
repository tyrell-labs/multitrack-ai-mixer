# R-045 verification (independent check, VERIFY-R045)

Overall verdict: **partially met, not verified.** Clause (b) passed on measured numbers. Clause (a) is only partly checked. Clause (c) is not met as written, because the before/after wavs are in docs/real-music/listening-pack/, not in release/. Clause (d) is met by the existing report.

## Commands run
- `python3 -m mixer run --stems /tmp/r045/stems5 --out /tmp/r045/out5` on a 5 s excerpt (10 s to 15 s) of the cached Clavier WAV, 48 kHz stereo. Output rate 22050 Hz.
- `python3 -m mixer run --stems /tmp/r045/stems60 --out /tmp/r045/out60` on the full cached file `data/cache/clavier-music-relaxing-piano-351844-Relaxing-piano-music-351844.wav` (60.696 s). Wall time 21.5 s.
- `python3 docs/real-music/measure.py <master.wav> --json` (the project's BS.1770 gated and 4x true-peak helper; the project's `mixer.engine` functions were also called and agree within 0.01 LU).
- `sha256sum` on the cached files (only the Clavier WAV hash was clearly captured; see clause a).

## Numeric results
- 5 s probe, master.wav: integrated -14.006 LUFS (engine), -14.0 (measure.py); true peak -2.061 dBTP.
- Full run, master.wav (60.696 s, 22050 Hz): measure.py integrated_lufs **-14.0**, true_peak_dbtp **-2.07**, sample_peak_dbfs -2.09. Engine re-measure: -14.003 LUFS, -2.073 dBTP.
- Checksums: Clavier cached WAV recomputed, matching the manifest item. The sha256 output for the other two cached files was not captured, so they are not verified.

## Per clause
- **(a) manifest has at least 3 real items, each with verbatim licence text, licence URL, checksum and reviewer evidence: NOT VERIFIED.** The manifest has 3 items with licence_url and licence_id. My read of data/manifest.json failed with a UnicodeDecodeError, so I did not confirm evidence_reviewed=true, evidence_url, or verbatim licence text for each item. The report (line 35) records an earlier state where the Clavier item had evidence_reviewed=false. The current value is unchecked.
- **(b) `mixer run` on a full-length real song meets -14 LUFS ±1 LU and true peak ≤ -1 dBTP: PASS (measured).** -14.0 LUFS, -2.07 dBTP on the 60.7 s Clavier song. This is one song, one run.
- **(c) listening pack with before/after wavs for real songs in the release: NOT MET as written.** The files exist in docs/real-music/listening-pack/ (before-input.wav, before-master-ungated.wav, after-master-gated-bs1770.wav, after-master.wav, after-master-target-m16.wav; all 48 kHz, 60.7 s). release/ contains no wav files (SUMMARY.md, assets, install files, snapshots only).
- **(d) real-audio failures written down: MET.** docs/real-music/real-music-report.md records the ungated engine measuring -11.61 LUFS (fail) before the gated BS.1770 fix, and the fix result of -14.00 LUFS.

## Not done
- Full manifest check (evidence fields, licence text, checksums of all 3 files).
- Measurement of the other two real songs.
- Copying before/after wavs into release/.

## Scale
5 s excerpt probe, then one full-length run (60.7 s, one song). No browser or UI test.
