# Landscape — multitrack AI mixer (phase 0, R-009/R-010)

Status: INITIAL SAVE — metadata only, zero audio downloaded, at most 1 item
record inspected per source. Terms below are being verified against upstream
pages; anything not yet checked is flagged UNVERIFIED and fails closed.
Do not use this file alone to clear an item: the phase-1 gate must re-check
the exact item record.

## Summary (initial)
- Candidates to judge (≥10): SLAKH2100, MUSDB18(-HQ), MedleyDB, Cambridge-MT,
  NSynth, MAESTRO, FMA, Jamendo, ccMixter, Freesound, GTZAN, IRMAS.
- Synthetic self-generated fixtures (R-012) are licence-cleanest for
  loader/detection/descriptor/determinism tests, but do NOT prove real-music
  holdout, separation quality or enhancement realism.
- Real multitrack holdout is the scarce resource: most stem datasets are
  non-commercial / research-only / per-track. Expect test-only usable,
  with training/redistribution shortfall — see data-licence-evidence.md.

## Capability fit (initial, to be refined)
| Capability | Best-fit data type | Notes |
|---|---|---|
| Stem loader, descriptors, determinism | Synthetic fixtures | Unlimited, labelled, deterministic |
| Instrument detection ≥85% | Synthetic + labelled real stems | Need labels per stem/track |
| Mix/master, rough-mix estimation | Real multitracks (aligned stems) | Synthetic is too clean |
| Separation (R-013) | Free-licence full songs, tagged "separated" | Not ground truth |
| Enhancement degraded pairs (R-032) | Any clean stem, damaged by us | Licence follows source stem |
| Real holdout | Small real multitrack set, frozen, song-level split | Scarce — prioritise acquisition |

## Libraries (brief — see library-candidates.md)
Separation, loudness, DSP and MIDI/synth choices are recorded separately;
no code reuse is approved until licence + maintenance are checked upstream.

## Recommendation (initial)
1. Build synthetic fixtures first (clears most phase-1 tests).
2. Clear a small real multitrack holdout (target 5–20 songs) under the
   most permissive verified terms available; tag NC/research items out of
   any distributed pack.
3. Use per-track sources (FMA/Jamendo/ccMixter/Freesound) only one item at
   a time, cleared at item level — never bulk.

## Unverified
Everything in this initial save. Refined version follows upstream lookups.
