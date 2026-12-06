# DECISIONS (queen log)

## Detector approach (R-015)
Pad is the only stereo stem in mixer/synth.py; keys vs guitar-lead differ by octave and saw-vs-sine harmonics; bass is the lowest-pitched. Approach: rewrite mixer/detect.py as a feature-based classifier using centroid, band fractions, onset/zcr transients, stereo width and pitch — not hand-tuned score arithmetic that ends up diagnosing everything as drums. Instruments/classes: drums, bass, keys, pad, guitar-lead, bvox. Reversible: previous version is in git history.

## CPU guard
mixer/descriptors.py K-weighting and detect feature loops are pure-Python scalar loops over ~176k samples at 22050 Hz; if this is too slow it will be vectorised with scipy.signal-style biquads, with an OpenMP/parallel path noted for later. The contract keeps sínth/detect/descriptors in the desktop CPU namespace for now.
