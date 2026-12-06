# Data licence evidence — multitrack AI mixer (phase 0, R-010)

Status: INITIAL SAVE — metadata only, zero audio downloaded, at most 1 item
record inspected per source. Rule: **unknown / unverified licence = REJECTED
(fail closed)** until the exact item record is checked upstream by the gate.
This file is evidence for builders; it is NOT the manifest and NOT the gate.

Verdict key: ALLOWED = terms as recorded support the stated use;
CONDITIONAL = usable only if stated item-level/tag conditions are met;
REJECTED = do not use for that purpose (incl. unverified).

## Summary table (initial — all UNVERIFIED until refined)
| # | Source | Licence (to verify) | Verdict (initial) |
|---|---|---|---|
| 1 | SLAKH2100 | TBD | UNVERIFIED → fail closed |
| 2 | MUSDB18 / MUSDB18-HQ | TBD | UNVERIFIED → fail closed |
| 3 | MedleyDB (v1/v2) | TBD | UNVERIFIED → fail closed |
| 4 | Cambridge-MT | TBD | UNVERIFIED → fail closed |
| 5 | NSynth | TBD | UNVERIFIED → fail closed |
| 6 | MAESTRO | TBD | UNVERIFIED → fail closed |
| 7 | Free Music Archive (FMA) | per-track, TBD | UNVERIFIED → fail closed |
| 8 | Jamendo | per-track, TBD | UNVERIFIED → fail closed |
| 9 | ccMixter | per-track, TBD | UNVERIFIED → fail closed |
| 10 | Freesound | per-sound, TBD | UNVERIFIED → fail closed |
| 11 | GTZAN | TBD | UNVERIFIED → fail closed |
| 12 | IRMAS | TBD | UNVERIFIED → fail closed |

Per-source sections with upstream link, exact licence, scope (dataset vs
track; audio vs annotations), attribution, allowed/rejected/conditional,
and concrete small item candidates (only where terms support them) follow
in the refined version after upstream lookups.

## Synthetic fixtures (licence chain)
Self-generated stems are clean only if every input is clean: MIDI/composition
source, sampler/drum-library, synth engine and any sample packs must each be
recorded. Generated output: record generator version + seed for determinism.
Synthetic data proves pipeline/determinism, not real-music generalisation.

## What the phase-1 builder must still do (not done here)
- Re-check each item's upstream record at acquisition time; record licence
  URL, scope, allowed use, attribution, checksum in data/manifest.json.
- Generate LICENSES.md / ATTRIBUTION.md from the manifest.
- Keep NC / research-only / separated items tagged and out of distributed
  packs and out of training if terms forbid it.
