# R-045 real-music test report (with R-030 licence part)

## Gate result
- `python3 tools/manifest_gate.py` → **exit 1**. Only error: `clavier-music-relaxing-piano-351844` has `evidence_reviewed=false`.
- Reason: the Pixabay evidence page (https://pixabay.com/music/) returns HTTP 403 to both plain and browser-style requests, so the CC0 statement for this track could not be read. The CC0 deed (https://creativecommons.org/publicdomain/zero/1.0/) was fetched and confirms the licence text only. Per the rule, the flag stays false. A human must open the Pixabay page and set `evidence_reviewed=true`.
- Kevin MacLeod and Scott Buckley items: `evidence_reviewed=true` (unchanged). CC-BY-4.0 legalcode fetched (data/cache/evidence/cc-by-4.0-legalcode.html).
- sha256 of the three cached files matches the manifest (Clavier a15b26b3…, Kevin 0cef3a3a…, Scott 1b86169d…).
- LICENSES.md / ATTRIBUTION.md were not regenerated because the gate refuses to generate docs while invalid.

## Master loudness fix (R-019 / R-045)
- Root cause: engine loudness was ungated K-weighting-lite. Gated BS.1770 excludes quiet passages, so the same master measured about 2.4 LU louder than target under gated measurement (-11.61 LUFS for target -14).
- Change: `mixer/descriptors.py` gains `bs1770_integrated_lufs` (numpy only, FIR K-weighting, 400 ms / 75 % overlap, −70 LUFS absolute and −10 LU relative gates). It matches docs/real-music/measure.py exactly on a 10 s excerpt (−17.0273502 vs −17.0273502).
- `mixer/engine.py` `master_mix`: gain converges on the gated measure (≤5 steps, ±0.3 LU) before any limiting; the true-peak ceiling is enforced last. `loudness_model` in info now reports the BS.1770 model.
- Existing engine/master tests were not changed.

## Test scale and results
- Step 2 (small scale): 10 s excerpt of the Clavier WAV at 48 kHz. Output −14.00 LUFS (measure.py), −1.91 dBTP.
- Unit tests: `python3 -m pytest tests/ -k "engine or master or loud" -q` → `20 passed, 94 deselected`.
- Step 3 (full size): 60.696 s Clavier song, 48 kHz stereo, default settings.

| file | integrated LUFS | true peak dBTP | in target |
|---|---|---|---|
| before (ungated engine) `listening-pack/before-master-ungated.wav` | −11.61 | −2.06 | LUFS **fail** |
| after (gated BS.1770) `listening-pack/after-master-gated-bs1770.wav` | **−14.00** | **−2.07** | LUFS **pass** (±1), dBTP **pass** (≤ −1) |

- Target −14 LUFS ±1 LU and ≤ −1 dBTP: **both met**. No limiter was needed (true peak was below the ceiling after gain).
- `listening-pack/after-master.wav` is the earlier ungated output and is kept for comparison; `after-master-target-m16.wav` is unchanged.

## Files changed
- `mixer/descriptors.py`: added `bs1770_integrated_lufs`, `k_weighting_fir`, `_biquad_ir`.
- `mixer/engine.py`: `master_mix` gain loop uses gated BS.1770, true-peak ceiling enforced last.
- `docs/real-music/licence-texts.txt`: appended dated licence review record (Clavier evidence NOT confirmed).
- `docs/real-music/listening-pack/before-master-ungated.wav`, `after-master-gated-bs1770.wav`: new.
- `docs/real-music/real-music-report.md`: this report.
- `data/cache/evidence/cc0-1.0-deed.html`, `cc-by-4.0-legalcode.html`: cached licence evidence (logged in data/downloads.jsonl).

## Open items
- Clavier `evidence_reviewed` must be set true by a human after reading the Pixabay track page. The gate stays red until then.
