# Decisions

## 2026-12-07 — Wake-up 114
- R-020 and R-040 are code-complete but UNVERIFIED. Queen has no run tools, and the last
  evaluate agent (eval-r020) hit its step limit before running anything. Assigned one cheap
  evaluate agent (verify-r020-r040) to actually execute the tests and report pass/fail with
  numbers. No further code changes until measured results exist.
- Decision: do not start Phase 4 (R-032–R-035) until R-040 (must, phase 4) is verified, since
  it is a must-have in the same phase. R-020 is "should" and lower risk.