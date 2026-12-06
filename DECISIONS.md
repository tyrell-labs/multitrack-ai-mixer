
## Wake 52 — retry R-041/R-029 and R-036/R-037/R-038 with narrow parallel builds
- Wake 51's two builders failed with no files written (write_file missing path arg; respect-ab ran out of time exploring). Rather than repeat broad tasks, split into two parallel, fully-specified builds with owned files:
  - respect-ab owns mixer/engine.py (append-only: untouched_chain, interpolate_chain, effective_chain, apply_chain_respect) + mixer/ab.py (level_match_pair, make_ab_pack) + tests/test_respect_ab.py. Key fact baked into spec: default chains apply HPF, so "EQ-only" expected output is built via design_biquad/apply_biquad, never raw input.
  - excerpts-build owns mixer/excerpts.py (detect_sections, ExcerptList, render_excerpts, render_full, approve_and_apply, spectral_distance, boundary_jump) + tests/test_excerpts.py. Key empirical facts baked in: global balance + single global master gain (per-excerpt balance/master breaks parity); excerpts are short (4x1.5s) so total <25% of a 30s fixture.
- Reversible: if either build fails again, split further (engine additions alone, then ab.py alone) rather than combining.
