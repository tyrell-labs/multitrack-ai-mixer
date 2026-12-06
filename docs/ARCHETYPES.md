# Synth archetypes + non-generalisation disclaimer

**Disclaimer (repeated in `mixer/detect.py` and `docs/phase1-contract.md`):**

> The detector in `mixer/detect.py` is rule-based and **tuned to the
> synthetic archetypes below. It does NOT generalise to real recordings.**
> Real-instrument accuracy needs R-011 real data (a labelled real-stem
> benchmark) that does not exist yet. Do not use its output on real audio
> as if it were a claim about real instruments.

## The six archetypes (`mixer/synth.py`)

| Instrument | Synthesis (deterministic, `random.Random(seed)`) | Typical detector cue |
|---|---|---|
| `drums` | Noise bursts (short decay) at beat, sub sine kick, occasional hat | Onset density high, centroid high (>4 kHz), band_energy_high > 0.35, ZCR > 0.5 |
| `bass` | Square + sub sine at low fundamental (~55–110 Hz), eighth-note envelope | Centroid < 600 Hz, low-band dominance, moderate onset rate, ZCR low |
| `keys` | Triangle chords (root + fifth + octave), off-beat stabs | Centroid ~1–2 kHz, mid-band, onsets ~ eighth notes, sustained chord tones |
| `pad` | Slow-attack triangle chord, full-bar envelope, lowpass feel | Very low onset density, low centroid, sustained, low ZCR |
| `guitar-lead` | Saw melody (sequential octave hops), vibrato-less envelope | Centroid ~1.5–3 kHz, ZCR moderate–high, more onsets than pad/keys |
| `bvox` | Sine "vowel" formant stack gliding between two pitches, legato | Centroid ~0.8–1.5 kHz, low onset density, smooth sustained, ZCR low–moderate |

Deterministic primitives: sine/square/saw/triangle primitives, AD/L
envelopes, and simple drum noise bursts seeded via `random.Random(seed)`.
Default scale: 8 s at 22050 Hz; generation of 30 sessions must stay < 60 s
(see `tests/test_synth.py`).

## What this is for

- Loader / descriptor / detector plumbing tests with known labels.
- A reproducible fixture set: `python -m mixer synth --seed N --out DIR`
  writes `labels.json` + `manifest.json` (contract §2).

## What this is not for

- Claims about real `drums`/`bass`/`keys`/`pad`/`guitar-lead`/`bvox`.
- Threshold tuning against real recordings, or any downstream mixing
  decision that depends on the *detector* being right on real stems.

## Path to real accuracy (R-011)

Acquire licensed real stems (data/manifest.json, gated by
`tools/manifest_gate.py`), build a labelled real-stem benchmark, and
either retune these rules or replace the detector with a learned model
trained/evaluated on that benchmark — with accuracy reported per
instrument, on held-out real data, before any real-audio claim is made.
