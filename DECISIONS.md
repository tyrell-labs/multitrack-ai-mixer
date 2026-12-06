# Wake 68 — Edits fix and R-020 test creation

## Context
Phase 2 core (R-036/R-037/R-038) verified wake 65. Phase 3 in progress:
- R-022/R-023: 8 pytest failures (wake 64) in edits validation & phrase parsing
- R-024: Profiles implemented (wake 66), not yet evaluated
- R-020: targeting.py and test_r020.py written (wake 67), not yet tested
- R-025: Album consistency report — not started

## This wake
1. verify-edits3 (evaluate): Run `pytest tests/test_edits.py -v` — verify R-022 (≥25 EN + ≥25 ES phrases, unknown rejected) and R-023 (validated edits, undoable, undo-all restores exact baseline). Fix any pytest collection issues (conftest.py or sys.path).
2. verify-targeting (evaluate): Run `python test_r020.py` and `python -m pytest test_r020.py -v` — verify R-020 targeting moves descriptors in stated direction. If test_r020.py has issues, write minimal probe.

## Remaining after this wake
- R-025 album consistency report (phase 3, should)
- R-028 static HTML report + interactive UI (phase 5)
- R-031 cost/speed report + README (phase 5)
- R-032–R-035 enhancement tiers (phase 4)
- R-039 rough mix as intent (phase 3, must)
- R-040 detect pre-processed tracks (phase 3, should)