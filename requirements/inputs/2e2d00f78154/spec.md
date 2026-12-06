# Multitrack AI Mixer (spec v0.7)

## Goal
An AI tool that complements Logic Pro. Input: the clean tracks (stems) of a session, plus a target (a reference you own, a preset, or a prompt such as "sound like the last Wilco LP"), and optionally **your own rough mix** of the song, made in Logic, so the tool knows what you want (a delay here, some distortion on that guitar). Tracks may already carry effects. Output: a chain per track, a mix, and a master, as rendered audio plus a plan you can recreate in Logic with its own plugins. Nobody knows yet how much of this is doable with our resources: finding out honestly is part of the project, and "not feasible as imagined, here is what is" is a valid result. A second goal: **regenerate poor recordings.** Tracks recorded with a poor microphone or room should come out sounding professional. The look of the tool is in the mockup (`design/mockup.html`).

## How Tyrell works on it
- **Alone.** Never wait for the user. Pick the default (section "Defaults"), log it in `DECISIONS.md`, continue.
- **Hard stops only:** spending beyond the budget, publishing, a legal blocker with no safe alternative, an irreversible action, or "infeasible" (then park the project; no more spend).
- **One review pack per phase** (`REVIEW.md` with listening files). The user reads it when he wants; work continues.
- **Split** into subprojects when parts are separable (for example: analysis core, test-data generator, rendering and CLI).
- **Small first:** tiny clips (5 to 10 s, 16 to 22 kHz, 2 to 5 stems) while developing; one full-size run only to confirm a phase.
- **Cheap models:** 95% of calls non-frontier. GPU only through one DECKARD proposal with measured evidence.

## Product rules
- **Runs on the user's machines:** one self-contained program for macOS (Apple silicon and Intel), Linux and Windows. Every dependency must work on all three. Linux built on the server; Mac and Windows built and smoke-tested by GitHub Actions on version tags only.
- **Respect the user's intent:** the rough mix counts as a target, with an adjustable weight against the reference and prompt, and as a starting point for levels and pan. Each track has a **respect** setting from 0 to 100% and a list of what the tool may still adjust (level, pan, EQ, compression, reverb or delay send). At 100% only the allowed adjustments are applied and nothing else changes; in between, the tool's changes are scaled down. The tool flags tracks that seem to carry effects already and suggests a higher respect. Respect can also be set in natural language ("keep the electric guitar as it is, only a little reverb and EQ") and is remembered per instrument class in the profile.
- **Iterate on excerpts, then apply to the whole song:** to save computation and AI cost, the user works on a **collection of 10 to 20 second excerpts** (the most relevant parts: for example verse, chorus, bridge, picked automatically and editable). All edits, re-runs and enhancement happen on the excerpts only. Once the user approves, the same settings are applied to the whole song, with a cost estimate shown first.
- **Fine-tune:** per-track level, pan, mute, solo, by hand or in natural language ("vocal 2 dB louder", "more room on the drums"). Common phrases work offline; an optional language model (user's own key, text only, never audio) handles free text. Every edit is validated, shown, undoable.
- **Profiles:** preferences are stored per album ("Sunday LP") as numbers: target, master settings, and offsets learned from the user's edits per instrument class. New songs start from the profile; a consistency report compares the songs.
- **Enhance (regenerate) tracks:** an optional per-track step that makes a poorly recorded track sound professional: first restoration (noise, room, missing high end, mic and tone matching), then, if feasible, generative regeneration of the sound. Suggested automatically when the analysis finds a poor recording; always reversible, the original stays selectable, and the performance (notes, timing, pitch) must not change.
- **Private by default:** everything runs locally and no audio leaves the machine; reference audio is analysed into numbers and not kept.
- **Optional cloud AI (opt-in):** the tool can connect to **OpenRouter** with the user's own key for the language-model features (natural-language commands), and through the same provider interface to a GPU service for audio models (enhancement, regeneration) if phase 0 finds none on OpenRouter (which is mostly text models; verify). Rules: off by default; key kept in the operating system's keychain; before anything is sent, the tool shows what will be uploaded (only the track being enhanced, never the whole session) and the estimated cost, and asks consent per session; a per-run cost cap set by the user; the tool works fully without it.

## Data (very important: for testing and for training)
Tyrell must **actively look on the internet** for clean material and use only what its licence allows.
1. **Real multitracks** with licences that allow research use, and **free-licence full songs** (CC0, public domain, CC BY) that can be split into stems with open-source separation. Mark separated stems as "separated" (imperfect; not ground truth).
2. **Synthetic sessions** rendered from MIDI with free sounds, with known stems and labels: unlimited, licence-clean, deterministic.
3. Every item is recorded in `data/manifest.json` (source, licence and its URL, type, allowed use, checksum). **No licence, no use**: the download tool refuses unknown licences. Items with non-commercial terms are tagged and kept out of anything that could be distributed.
4. Downloads go to `data/cache/` (not in git); the repo keeps only the manifest, the download log and scripts. Use short excerpts.
5. **Degraded pairs:** damage clean stems on purpose (low-pass, noise, room reverb, cheap-mic tone, clipping) to get "poor in, clean out" pairs for training and testing the enhancement.
6. Splits by song (no leakage); the held-out test set is never used for tuning. Candidate sources to verify (not to trust): Slakh, MedleyDB, Cambridge-MT, MUSDB18, ccMixter, Free Music Archive, Jamendo, Freesound.

## Phases (each ends with measured exit criteria and a review pack)
| # | Phase | Exit |
|---|---|---|
| 0 | Research and feasibility, data survey | `research/feasibility.md`: verdict per capability (including which cloud providers offer audio enhancement models, at what cost per minute, and what OpenRouter does and does not offer), recommended approach, cost, data sufficiency; at least 10 data sources judged, 3 usable |
| 1 | Analysis core, test data, cross-platform build | Stems loaded, instruments detected, descriptors extracted; at least 30 test sessions; smoke test passes on 3 platforms |
| 2 | Rule-based baseline, excerpt workflow, manual controls, static report | Beats "all faders at unity" on every test session |
| 3 | Reference, prompt, natural language, profiles | Closer to the reference than the baseline on held-out sessions |
| 4 | Track enhancement (restoration, then generative if feasible) and other learned parts | On degraded test stems the enhanced result is measurably closer to the clean original than the untouched one; cost per run reported |
| 5 | Usable tool: CLI plus local web interface like the mockup | Install and run on all three platforms |

## Requirements (each has a check)
1. **Feasibility report** with sources and licences, one verdict per capability.
2. **Data manifest and licence gate:** every dataset item has a recorded licence; `LICENSES.md` and `ATTRIBUTION.md` are generated from it.
3. **Data acquisition:** scripts fetch allowed items into `data/cache/`, resumable, polite, size-capped.
4. **Synthetic session generator:** deterministic, labelled stems, small default scale.
5. **Separation pipeline** for free-licence songs, tagged "separated", with quality numbers.
6. **Stem loader:** mixed formats and rates, clear error naming the bad file.
7. **Instrument detection:** at least 85% correct on labelled test sessions.
8. **Reference descriptors** (loudness, tone, dynamics, width) as numbers only, reproducible.
9. **Per-track chains** with safe parameter ranges, no clipping.
10. **Mix balance** beats the unity baseline on tonal balance and masking; peak below 0 dBFS.
11. **Master** at −14 LUFS (configurable) within ±1 LU and true peak at or below −1 dBTP.
12. **Reference and prompt targeting** move the result in the stated direction.
13. **Manual controls** per track (level within 0.1 dB of the request), in the interface and `mixer set`.
14. **Natural-language commands:** at least 25 common phrases in English and Spanish, offline; unknown phrases are rejected, never guessed.
15. **Edits** validated against `mix-edit.schema.json`, undoable; undo-all restores the exact baseline render.
16. **Profiles** (`profile.schema.json`): a new song starts from it; learned offsets per instrument class can be shown and reset.
17. **Album consistency report:** loudness spread and tonal distance across songs.
18. **Plan output:** `mix-plan.json` (schema-validated) and `mix-plan.md` with Logic Pro stock-plugin steps.
19. **Deterministic render** of `mix.wav` and `master.wav`; one-command CLI `mixer run`.
20. **Static HTML report** (`mixer report`) and **interactive local interface** matching the mockup; works offline.
21. **A/B listening pack** per phase, levels matched within 0.5 LU.
22. **Cross-platform builds and releases:** macOS, Linux, Windows, checksums, Homebrew formula; one batched approval per phase.
23. **Cost and speed report** per run; README with how to export stems from Logic and apply the plan.
24. **Enhancement, restoration tier:** per-track denoise, dereverb, bandwidth extension and tone matching. Check: on degraded copies of clean test stems, spectral distance and signal-to-noise ratio to the clean original improve versus the untouched degraded track on at least 80% of the stems.
25. **Enhancement, generative tier (research):** regenerate the sound of a poor recording with an AI model, if the phase 0 verdict says feasible. Check: beats the restoration tier on the same degraded test set, or the verdict says why not. May need a GPU: only through one DECKARD proposal with measured evidence.
26. **Fidelity guard:** enhancement never changes the performance. Check: pitch and onset timing stay within 10 cents and 10 ms of the original; no new notes appear; the original is one click away and A/B is level-matched.
27. **Optional cloud backend:** a provider interface with OpenRouter (language models) and at least one GPU audio service if phase 0 finds one; key in the OS keychain; consent and cost estimate before any upload; per-run cap. Check: with the cloud off, no network request is made; with it on, a mocked provider receives only the chosen track and the estimate shown matches the charge within 20%.

28. **Excerpt selection:** the tool picks 3 to 5 representative excerpts of 10 to 20 s (different sections, loudest and quietest parts) from the stems; the user can move, resize, add or remove them. Check: on test songs the picks cover at least 3 different sections; edits to the list are kept.
29. **Iterate on excerpts:** all edits, re-runs and enhancement work on the excerpts only, with the time and the cost of each iteration shown, plus what was saved versus the full song. Check: a full iteration on 4 excerpts takes under 25% of the time of the full song, and no cloud request carries audio outside the excerpts.
30. **Approve and apply to the whole song:** one action applies the approved chains, mix, enhancement and master to the full song, after showing a time and cost estimate. Check: loudness and peak targets still hold on the full song; no clicks or jumps at section changes; each excerpt of the full render matches the approved excerpt result within 0.5 dB loudness and 0.1 spectral distance.

31. **Rough mix as intent:** an optional stereo rough mix of the same song is analysed as a target (descriptors) and used to estimate each stem's starting level and pan; its weight against reference and prompt is adjustable from 0 to 100%. Check: on test songs whose rough mix is a known mix of the stems, estimated levels are within 1.5 dB and pan within 10% of the true values; at weight 100% the result is closer to the rough mix than the baseline is.
32. **Detect pre-processed tracks:** flag tracks that already carry delay, reverb or distortion and suggest a higher respect. Check: on synthetic stems with those effects added, at least 80% are flagged and at most 15% of dry stems are.
33. **Respect control per track:** 0 to 100% plus allowed adjustments (level, pan, EQ, compression, reverb or delay send), in the interface, by command and in natural language, saved in the plan and the profile. Check: at 100% with only EQ allowed, the output differs from the input by the EQ alone (difference within −60 dB of the expected filter result); at 50% the parameters are halfway between untouched and the tool's proposal.

## Budget and limits
Total about $38 (about €35) for the project and all subprojects (subprojects are paid out of it). Rough split: phase 0 about €5; phases 1 to 3 about €15; phases 4 and 5 about €15, only if earlier phases pass. Spread over the weeks; time does not matter, cost does. The generative enhancement may not fit in this budget on CPU: if so, deliver the restoration tier and a costed plan for the rest. CPU only on the server. CI on tags only.

## Defaults (so nobody has to ask)
Loudness −14 LUFS / −1 dBTP. Process at 48 kHz float, render 24-bit WAV. Python packaged as one executable per platform unless phase 0 shows Rust or Go is better. Rules before machine learning. Command line first, report in phase 2, web interface in phase 5. Profiles are local JSON files. Enhancement is off by default and suggested when the analysis finds noise, a narrow bandwidth or a lot of room. Unclear requirement: take the simplest reading, record it, build it. Unclear licence: skip the item.
