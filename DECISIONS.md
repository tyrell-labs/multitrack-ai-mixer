
## Wake 96 — decision
- Second processed rewrite (instrument-conditional features) still left no passing pytest run; verify-phase3 timed out before running anything. Dispatched 2 parallel disjoint tasks: fix-processed2 (R-040, owns only mixer/processed.py, diagnostic score-distribution run first then minimal tuning, pooled 30 dry + 90 processed at 5s@22050Hz) and verify3b (read-only R-039/R-025/R-020, both pytest and plain-script runs with numbers). No release; phase 3 remains open after this wake.
