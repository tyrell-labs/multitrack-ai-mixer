# DECISIONS — multitrack-ai-mixer

<!-- Append-only log. Never edit past entries. -->

## 2026-12-06 — Wave 34: parallel R-013 / R-030 fixes
- **Context:** Phase-1 verification left two small, well-scoped gaps: 3/13 separation tests failing (SI-SDR inf tolerance, filterbank peak-picking, n_stems=6.5 silent int coercion) and R-030 lacking local wheel+SHA256+venv smoke evidence. Neither blocks Phase-2 start, so both fixes run in parallel with disjoint file ownership.
- **Decision:** sep-fix2 owns mixer/separate.py + tests/test_separate.py + docs/separation.md (fix root causes, keep real assertions, update §6 with final green run). pack-verify2 owns docs/phase1-evaluation-r030d.md + formula/mixer.rb, package.yml, README.md only if a concrete bug is found (offline wheel build, SHA256 sidecar, fresh-venv smoke, honest Linux-only verdict).
- **Reversible:** docs append-only; code fix is limited to rejecting non-integer n_stems, which is a stricter validation (behavior change is intentional and documented).

## 2026-12-06 — Wave 35: R-013 final ordering fix + phase-1 close-out
- **Context:** sep-fix2 left exactly one failure: `si_sdr()` in mixer/separate.py returns `+inf` when both numerator and denominator are zero (zero estimate). Documented semantics say zero-projection ⇒ `-inf`; the `den<=0` check runs first. Fix is a reorder, not a semantic change.
- **Decision:** (1) One small build task (tier cheap) owns ONLY mixer/separate.py si_sdr ordering + docs/separation.md §6 numbers + a short errata append to docs/phase1-evaluation-r013-r030.md. No test weakening, no manifest/song admission. (2) One independent evaluation task runs after in the same wake-up against final disk state and gives honest per-requirement verdicts for the whole Phase-1 set it can check (R-012..R-016, R-030, plus re-check R-013/R-030 prior FAILs now fixed). Real free-licence songs remain explicitly out of evidence: manifest items=[] and DECISIONS requires human licence review; the honest Phase-1 claim is synthetic-only separation + packaging, NOT real-song separation.
- **Reversible:** reorder is a 2-line swap; evaluation is read-only.

