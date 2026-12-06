# DECISIONS (queen log)

## Detector approach (R-015)
Pad is the only stereo stem in mixer/synth.py; keys vs guitar-lead differ by octave and saw-vs-sine harmonics; bass is the lowest-pitched. Approach: rewrite mixer/detect.py as a feature-based classifier using centroid, band fractions, onset/zcr transients, stereo width and pitch — not hand-tuned score arithmetic that ends up diagnosing everything as drums. Instruments/classes: drums, bass, keys, pad, guitar-lead, bvox. Reversible: previous version is in git history.

## CPU guard
mixer/descriptors.py K-weighting and detect feature loops are pure-Python scalar loops over ~176k samples at 22050 Hz; if this is too slow it will be vectorised with scipy.signal-style biquads, with an OpenMP/parallel path noted for later. The contract keeps sínth/detect/descriptors in the desktop CPU namespace for now.

## Probe findings wake-up 27 (R-015, detect-fix5)
On 2 s, 16 kHz sessions (seeds 0-1): pad was the sole 2-channel stem, L/R correlation ~1.0, onset density 1.5-2.5/s, centroid 633-866 Hz. Keys centroid 542-752 Hz vs guitar-lead 3048-3250 Hz (guitar higher presence/high fractions). Bass low fraction 0.89-0.98, centroid 190-263 Hz. Decision order to try: stereo->pad first, then low-centroid/low-fraction->bass, high-transient/ZCR->drums, centroid>~1500->guitar-lead, remainder keys vs bvox by harmonic/onset features. Current detector still 115/180 (0.639); target >=153/180 (0.85). Reversible: git history.
