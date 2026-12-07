# Multitrack AI Mixer — decisions log

## Wake 97 — parallel fix dispatch
- R-020 failed only on prompt spectral_centroid (3072.78→3072.78 Hz). R-040 detector saturates on dry stems after 3 attempts.
- Dispatched 2 parallel single-file fixes (disjoint ownership): fix-r020-centroid (mixer/targeting.py) and fix-r040-final (mixer/processed.py).

## Wake 98 — narrowed single-file fixes
- fix-r020b (mixer/targeting.py): diagnostic + minimal fix, gate on test_r020.py + pytest. Failed (time cutoff).
- fix-r040b (mixer/processed.py): max-of-three-ramps rewrite, gate pytest + plain. Failed (score still saturates).

## Wake 99 — diagnosis before next fix
- Root cause hypotheses:
  - R-020: peak_gain_db at default 1 kHz may be too weak; high_shelf or higher peak freq needed; also possible overwrite vs accumulate across tracks.
  - R-040: per-class feature overlap too high (dry vs EQ bump/tilt medians overlap); need non-saturated, capped sub-scores with thresholds from fresh per-class dump.
- Dispatched 2 cheap diagnostic agents (no edits): diag-r020 and diag-r040 to confirm exact numbers before next fix round.
- No release requested: phase 3 must-haves R-020 and R-040 remain unverified.