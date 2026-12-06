# Wake 74 — phase 3 source fixes

## Context
R-024 verified last wake (19 tests). R-020, R-022, R-023 repeatedly blocked by genuine
source-code bugs, not import issues. Prior agents were told not to edit source, so nothing
was fixed.

## Decisions
- R-020 (targeting): fix mixer/targeting.py — wrong reference_descriptors() call signature
  (2 args vs 1 StemData) at ~lines 191/197, and frozen-dataclass mutation at ~448.
- R-022/R-023 (edits): fix mixer/edits.py EditManager undo/undo_all semantics and
  validate_edit schema edge cases per tests/test_edits.py.
- Assigned fix-phase3 (build, smart, $0.15) to fix BOTH source files and run
  `python test_r020.py` + `pytest tests/test_edits.py -q`, reporting verbatim results.
- No release request this wake; verification of R-020/R-022/R-023 pending an independent
  evaluate agent next wake.