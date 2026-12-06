# DECISIONS.md (multitrack-ai-mixer)

## Wake 80 — decision
- Fix existing source bugs rather than rewrite modules (cheaper, keeps verified interfaces):
  1. `mixer/targeting.py`: `reference_descriptors()` called with 2 positional args (signature takes 1: StemData or path) at lines ~191/197 — construct `StemData` and pass a single arg.
  2. `mixer/targeting.py`: frozen `TargetDescriptor` mutated via `setattr` at ~line 448 — build a new instance via `dataclasses.replace`/constructor instead.
  3. `mixer/edits.py`: `EditManager` undo/undo_all semantics + `validate_edit` schema edge cases fail `test_undo_single`, `test_undo_all_exact_baseline`, `test_multiple_edits_sequence`, `test_invalid_edits_rejected` — align implementation with `schemas/mix-edit.schema.json` and the test expectations.
- Verification: `python /work/test_r020.py` (R-020) and `pytest /work/tests/test_edits.py -v` (R-022/R-023). Scale: 3-5 stems @ 16 kHz, 10 s (small, per PLAN.md testing rule).
- Reuse: existing tests and schema are the contract; no new libraries.
- Reverse: if fixes fail, revert `mixer/targeting.py` and `mixer/edits.py` to HEAD and report the failure to the user.

## Context
14/33 requirements verified. R-024 profiles verified (19 tests). R-020, R-022, R-023 blocked by these bugs. Budget spent $4.817 of $38.
