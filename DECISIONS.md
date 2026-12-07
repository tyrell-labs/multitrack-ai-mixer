# Decisions — multitrack-ai-mixer

## Wake-up 105 — Phase 3 blockers R-020 and R-040

### Context
18 of 33 requirements verified. Phase 3 must-haves R-020 (targeting) and R-040 (processed detection) are still failing. Both have had multiple failed fix attempts (fix-r020f/g, fix-r040f/g). Budget spent $5.89 of $38.

### R-020 root cause (confirmed in code, not yet test-verified)
`mixer/targeting.py` `Adjustment.to_chain_updates()` mapped `spectral_centroid_hz` -> `peak_gain_db` (a peak filter defaulted to 1000 Hz). A 1 kHz peak does not move the spectral centroid much. The engine already exposes `high_shelf_gain_db` / `high_shelf_freq_hz` (default 6000 Hz). The one-line fix is to map `spectral_centroid_hz` -> `high_shelf_gain_db`. The prior agent (fix-r020g) appears to have applied this edit and written `tests/test_targeting.py`, but ran out of steps before running the test, so it is UNVERIFIED.

**Reversal:** revert the single mapping line in `to_chain_updates()` back to `peak_gain_db` if the shelf approach fails the >=100 Hz centroid-shift test.

### R-040 root cause (confirmed by diagnostics)
Single crest-factor threshold cannot separate processed from dry: dry p10 crest ~9 dB overlaps compression p80 ~10-11 dB. A multi-feature global-threshold attempt (fix-r040g) reached 90/97% TP on EQ/compression but 70% dry FP, because HF ratio varies by stem type (drums ~-10 dB vs pad ~-70 dB) so no single global center works.

**Chosen approach (not yet implemented):** per-stem-baseline comparison — compare each stem's features against the median feature vector of the other stems in the same session, flag only clear deviations in the processed direction. This removes cross-stem-type variance.

**Reversal:** revert `mixer/processed.py` to the previous global-threshold version in git history if the per-stem baseline cannot hit >=80% TP / <=15% FP.

### Assignments this wake-up
- fix-r020g (build, smart, $0.10, parallel): verify the high_shelf mapping and run tests/test_targeting.py at 5s@22050Hz, 3 stems. Report measured centroid delta.
- fix-r040g (build, smart, $0.12, parallel): rewrite processed.py with per-stem-baseline detection, calibrate on diag_r040.py distributions, target >=80% TP / <=15% FP.

Both touch disjoint files (targeting.py vs processed.py) and run in parallel.

### Status
Assignments dispatched; results pending. R-020 and R-040 remain unverified until the agents report. Phase 4 (R-032..R-035) not started.