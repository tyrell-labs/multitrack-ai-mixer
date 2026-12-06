# Phase 0 sourcing survey — restored (R-009, documentation recovery)

Status: RESTORED FROM PRIOR EVIDENCE, NO FRESH NETWORK CALLS. Metadata only.
No audio downloaded, no item admitted. This file restores the survey that was
overwritten by a stub, reconstructing from `research/data-licence-evidence.md`,
prior agent reports in `.tyrell/outbox/done/`, and the stub's initial-check
notes. Git history was not accessible with the available tools in this run, so
nothing here is upgraded: a source is only "prior verified upstream" where the
prior evidence/stub explicitly says a check succeeded. Everything else is a
judged candidate. Fail-closed: unknown/unverified licence = rejected.
Spec v0.7 / PLAN phase 0: judge ≥10 sources, identify ≥3 usable, or report
the shortfall. Research-only multitracks, redistributable full-song candidates
and local synthetic fixtures are counted separately.

## Headline shortfall (explicit)

**Verified usable: 0 of the ≥3 required.** No source below has, in restored
prior evidence, an exact-item licence + allowed-use + checksum verified
upstream for redistribution. The three prior-successful lookups (MUSDB README,
a Wikimedia Commons file record, a Freesound exact-item record) establish only
that a page/record was accessible — grants and fitness were still "verifying"
in the stub — so they are NOT counted as usable. This shortfall is a phase-0
feasibility finding, not permission to assume licences. R-010 (manifest/gate)
is separate and admits nothing from this survey without its own exact-item gate.

## How to read verdicts

- PRIOR-VERIFIED-ACCESS: upstream page/record was reached in a prior run
  (not re-checked in this recovery; no network calls made).
- PRIOR-FAILED-LOOKUP: a prior upstream attempt failed; that is not a licence
  and not a rejection of the source's terms, only of that access attempt.
- CANDIDATE-UNVERIFIED: judged from prior knowledge / prior notes, not
  upstream-verified in restored evidence. Must be re-verified item-by-item.
- All licence statements below are caveats to re-check, not grants.

## Judged sources (≥10)

1. **MUSDB-HQ (sigsep/musdb)** — https://github.com/sigsep/musdb
   Prior-verified-access: upstream README accessible (stub). Candidate
   multitrack/stem benchmark (100 tracks, stems + mixtures). Licence caveat:
   code/data terms differ; underlying track rights are not thereby cleared for
   redistribution. Verdict: CANDIDATE for research/testing only until exact
   item terms checked; not counted usable.
2. **Slakh2100 (facebookresearch/slakh)** — https://github.com/facebookresearch/slakh
   Prior-failed-lookup: www site certificate mismatch in prior run.
   Synthetic MIDI-rendered mixtures/stems, large scale. Caveat: synthetic
   provenance does not auto-clear sample/MIDI rights. Verdict: CANDIDATE-UNVERIFIED.
3. **Cambridge Music Multitrack (Cambridge-MT)** — upstream catalog
   (github.com/cambridge-music-multitrack). Prior-failed-lookup: catalog
   returned 403. Real multitracks, research-oriented. Caveat: research use
   ≠ redistribution/commercial use. Verdict: CANDIDATE-UNVERIFIED.
4. **Zenodo (distribution endpoint, e.g. MUSDB-HQ record)** — https://zenodo.org
   Prior-failed-lookup: HTML lookups timed out. A host, not a licence; each
   record carries its own licence/DOI. Verdict: CANDIDATE-UNVERIFIED; judge
   per-record, never by host.
5. **Wikimedia Commons** — https://commons.wikimedia.org
   Prior-verified-access: a file record was accessible; grant/fitness still
   unverified in stub. Per-file CC licences, attribution required, individual
   tracks are not multitracks. Verdict: CANDIDATE-UNVERIFIED; at most 1 item
   record per source may be gated under R-010.
6. **Freesound** — https://freesound.org
   Prior-verified-access: an exact-item record was accessible; grant/fitness
   still unverified in stub. Per-item CC BY / CC BY-NC, account/API terms,
   NC bars redistribution/commercial use. Verdict: CANDIDATE-UNVERIFIED.
7. **ENST (Real World Instrument Classification / ENST dataset)** — 
   https://www.tsa.inesc.pt/enst/ (known upstream homepage; not re-checked).
   Labelled solo instrument recordings held by institution. Caveat: likely
   research/non-redistributable. Verdict: CANDIDATE-UNVERIFIED.
8. **GTZAN / IRMAS** — GTZAN (marsyas) and IRMAS (universitat Pompeu Fabra,
   https://www.upf.edu/en/research/creativity-music-technologies/research-groups/music-technology-group/datasets/irmas-audio-data-for-music-instrument-classification.html;
   not re-checked). Genre/instrument classification, mostly full mixes, not
   clean stems. Caveat: mixed rights, download registration historically.
   Verdict: CANDIDATE-UNVERIFIED, poor fit for stem work.
9. **Jamendo / Free Music Archive / Musopen (CC full-song candidates)** —
   https://www.jamendo.com , https://freemusicarchive.org ,
   https://www.musopen.org (not re-checked). Per-track CC licences; full songs,
   not aligned multitracks; provenance/quality varies. Caveat: per-item
   licence + attribution, NC/SA variants. Verdict: CANDIDATE-UNVERIFIED,
   counted only as full-song candidates, not multitracks.
10. **Openverse / Wikimedia audio aggregation** — https://openverse.org
    (authoritative search docs; not re-checked). Aggregates per-item licences
    from upstream hosts; aggregation is not a grant. Verdict:
    CANDIDATE-UNVERIFIED, useful discovery index only.
11. **Local synthetic fixtures (generated, no internet source)** — planned in
    PLAN phase 1 (deterministic labelled fixtures). Not an internet source and
    not counted toward the ≥10 internet sources or ≥3 usable; they are the
    fallback that keeps phase 1 unblocked despite the shortfall above.
    Verdict: BUILD (separate from this survey).

## Cost assumptions (preserved, unverified pricing flagged)

Offline-first per BRIEF/PLAN: no cloud/GPU spend approved in phase 0; research
at metadata scale only. Authoritative documentation for provider terms (to be
checked at the gate, NOT verified here): Freesound licence/terms pages via
https://freesound.org/help/ , Zenodo record licence fields via
https://zenodo.org , Commons file pages via https://commons.wikimedia.org .
**Unverified:** any pricing, rate limits, API-key or download-quota claims for
Freesound/Zenodo/aggregators are NOT established by restored evidence — do not
budget against them. Prior surviving assumption: prefer free, well-licensed
sources; if proof is weak, leave the item out and report the shortfall.

## For builders (R-010 and later)

Admit nothing from this list without exact-item upstream licence, allowed use
and checksum through the R-010 gate (`research/data-licence-evidence.md`).
Research-only (MUSDB, Cambridge-MT, Slakh) must stay out of anything
distributed; NC items likewise. Re-run fresh upstream checks in a later,
budgeted run — this recovery made zero network calls and upgraded no evidence.
