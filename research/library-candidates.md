# Library candidates — multitrack AI mixer (phase 0, R-009)

Status: DOCUMENTATION ONLY. No downloads/builds/tests. Licences below are from
prior knowledge and MUST be re-verified against upstream LICENSE files at the
phase-1/2 gates before any reuse; anything unverified fails closed (see
`research/data-licence-evidence.md`). Model weights are judged separately from
source code. Release/maintenance evidence is indicative, not verified this run.

## Candidates

| Name | Licence (code / weights) | Release & maintenance evidence | Fit | Verdict | Rationale |
|---|---|---|---|---|---|
| librosa | ISC / n/a | Long-lived, widely used; recent releases | STFT, features, descriptors (R-016) | ADOPT (verify) | Standard, pure-Python, CPU; core for analysis. Pin version. |
| python-soundfile (SoundFile.py) | BSD-3 / n/a | Active, wraps libsndfile | Mixed-format load (R-014) | ADOPT (verify) | Reliable format coverage; error must name bad file (wrap it). |
| Pedalboard (Spotify) | GPL-3.0 / n/a | Active upstream | DSP chain renderer (R-017/018) | ADAPT or BUILD | GPL copyleft is the blocker for distribution; use only if full GPL compliance accepted, otherwise build chain on numpy/scipy. Decision needed before phase 2. |
| pyloudnorm | Unverified (possibly LGPL/MIT — verify) | Small, low activity | Loudness/true-peak (R-018) | ADAPT or BUILD | Tiny surface; implementing BS.1770 loudness + oversampled TP in-house may be simpler than licensing unknown. Verify first. |
| Essentia | Apache-2.0 / n/a | Active (MTG) | Descriptors, instrument/mood (R-015/016) | ADOPT selectively | Strong descriptor set; C++ dep adds packaging weight (R-030) — take only needed extractors. |
| Demucs | Code: MIT-style open / weights: separate research allocation — verify | Active (Meta) | Optional separation (R-013) | ADOPT optional | Only for optional labelled separation; weights licence + model size are separate decisions. Not on core path. |
| TorchTorchAudio | BSD-3 / weights separate | Active (PyTorch) | ML restoration/generation (R-032/034) | REJECT (default) | 200 MB+ dep, GPU pressure, weights licensing; only if conditional generative gate passes. |
| Basic Pitch (Spotify) | Apache-2.0 / weights under same — verify | Active | Pitch/onset features | REJECT (initial) | Pitch not needed for mix descriptors; revisit if R-015 needs it. |
| pretty_midi | MIT / n/a | Maintained | MIDI fixtures only | REJECT | No MIDI in scope; generated audio fixtures suffice (R-012). |
| PyInstaller | GPL-2.0 (bootloader exception) / n/a | Active | Native packaging (R-030) | ADOPT (verify) | Cheapest cross-platform bundle path; signing/notarisation still per-OS work. |
| aubio | GPL-3.0 / n/a | Slow maintenance | Onset/tempo | REJECT | GPL + stale vs librosa/Essentia overlap. |
| crepe | MIT / weights: CC-BY-NC variants — verify | Inactive | Pitch tracking | REJECT | Non-commercial weights risk + no fit for mixing descriptors. |

## Verdict summary

Core adopt: librosa, python-soundfile, PyInstaller (all verify licence at gate).
Selectively adopt: Essentia extractors, Demucs (optional only). Build in-house:
DSP chain (unless GPL accepted for Pedalboard), loudness/true-peak, NL parser
(R-022, rule-based, no LLM), profile/plan schemas. Reject by default:
TorchAudio/ML restoration, Basic Pitch, aubio, crepe, pretty_midi — revisit only
if a phase gate proves need.

## Licence discipline

Code licence ≠ weights licence ≠ training-data licence. Every adoption needs:
upstream LICENSE URL, version pinned, weights/data licence recorded separately
in the R-010 manifest, LICENSES.md/ATTRIBUTION.md regenerated. Unknown =
rejected, fail closed. No candidate is approved for reuse until gate re-check.
