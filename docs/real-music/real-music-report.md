# R-045 real-music test report (with R-030 licence part)

## Gate result
- `python3 tools/manifest_gate.py --validate-only`: **FAILS**. Error: `items[2] (clavier-music-relaxing-piano-351844): evidence_reviewed must be explicitly true`.
- I set `evidence_reviewed=false` on purpose. A human has not reviewed the Pixabay evidence page, and the gate policy requires that review. Because the gate rejects the manifest, LICENSES.md and ATTRIBUTION.md were NOT regenerated.
- To unblock: a human reviews https://pixabay.com/music/ for this track, confirms CC0-1.0, then sets `evidence_reviewed` to true. Then run `python3 tools/manifest_gate.py` to regenerate both docs.

## Mixer run (full length, test scale = full 60.696 s track)
Command: `python3 -m mixer run --stems data/cache/clavier-music-relaxing-piano-351844-Relaxing-piano-music-351844.wav --out docs/real-music/run/ --sr 48000`

Measured with `docs/real-music/measure.py` (BS.1770 K-weighting and gating, 4x oversampled true peak):

| file | LUFS (integrated) | true peak dBTP | result |
|---|---|---|---|
| run/master.wav (default target -14) | **-11.61** | -2.06 | LUFS MISS (target -14 ±1), dBTP ok (≤ -1) |
| listening-pack/after-master-target-m16.wav (`--master-lufs -16`) | **-13.6** | -2.08 | loudness does not follow target |

## Findings and limits
- **Loudness miss.** The default master is about 2.4 LU too loud. `--master-lufs -14` is the default, so re-running with it gave a byte-identical master (same sha256 906ed023...), a no-op. `--master-lufs -16` moved the output to -13.6 LUFS, not -16. So the master gain stage does not hit its LUFS target on this real song. The likely cause is the limiter in `mixer/engine.py` (`master_mix`) capping gain to keep the true peak under -1 dBTP. I did not change the engine (not in my scope). The fix belongs to the engine owner.
- True peak holds at about -2 dBTP, under the -1 dBTP ceiling.
- The input was a single stereo stem (no multitrack separation), so this tests the master stage only.
- Measurement is my own K-weighting implementation in measure.py, not a reference meter. Treat ±0.1 LU as approximate. I did not cross-check against a reference tool.

## Licence table
| item | licence | URL | sha256 | status |
|---|---|---|---|---|
| Clavier Music "Relaxing piano music 351844" WAV 48 kHz stereo 60.696 s | CC0-1.0 | https://creativecommons.org/publicdomain/zero/1.0/ ; source https://pixabay.com/music/ | a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093 | evidence_reviewed=false (blocks gate) |
| Kevin MacLeod "Stay The Course" MP3 | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/legalcode | not re-verified here | existing manifest item |
| Scott Buckley "Pathfinder" OGA | CC-BY-4.0 | https://creativecommons.org/licenses/by/4.0/legalcode | not re-verified here | existing manifest item |

Verbatim licence references and evidence notes are in `docs/real-music/licence-texts.txt`. No new manifest keys were added (the 12-key schema is kept).

## Files
- `data/manifest.json`: Clavier item added (12 keys, same schema as existing items).
- `docs/real-music/measure.py`: LUFS and dBTP measurement script (numpy).
- `docs/real-music/licence-texts.txt`: licence texts and evidence URLs.
- `docs/real-music/run/`: mixer output (mix.wav, master.wav, mix-plan.json/.md).
- `docs/real-music/listening-pack/`: before-input.wav, after-master.wav (default), after-master-target-m16.wav.
- `docs/real-music/real-music-report.md`: this report.
