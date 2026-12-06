# DECISIONS — multitrack-ai-mixer

<!-- Append-only log. Never edit past entries. -->

## 2026-12-06 — Wave 34: parallel R-013 / R-030 fixes
- **Context:** Phase-1 verification left two small, well-scoped gaps: 3/13 separation tests failing (SI-SDR inf tolerance, filterbank peak-picking, n_stems=6.5 silent int coercion) and R-030 lacking local wheel+SHA256+venv smoke evidence. Neither blocks Phase-2 start, so both fixes run in parallel with disjoint file ownership.
- **Decision:** sep-fix2 owns mixer/separate.py + tests/test_separate.py + docs/separation.md (fix root causes, keep real assertions, update §6 with final green run). pack-verify2 owns docs/phase1-evaluation-r030d.md + formula/mixer.rb, package.yml, README.md only if a concrete bug is found (offline wheel build, SHA256 sidecar, fresh-venv smoke, honest Linux-only verdict).
- **Reversible:** docs append-only; code fix is limited to rejecting non-integer n_stems, which is a stricter validation (behavior change is intentional and documented).
