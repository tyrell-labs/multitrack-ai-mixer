# Phase 2 Verification — R-036 / R-037 / R-038

**Date:** 2025-01-16  
**Test scale:** 30 s synthetic session @ 22.05 kHz, 4 stems (drums, bass, keys, vocals)  
**Full-size confirmation:** pytest `tests/test_excerpts.py` — 3 passed in 28.50 s

---

## R-036 Excerpt selection

**Requirement:** On test songs the picks cover at least 3 different sections; edits to the list are kept.

| Metric | Value |
|--------|-------|
| Number of excerpts detected | 4 |
| Excerpt 0 | start_s=1.9998, end_s=3.4998 |
| Excerpt 1 | start_s=9.9998, end_s=11.4998 |
| Excerpt 2 | start_s=17.9997, end_s=19.4997 |
| Excerpt 3 | start_s=25.9997, end_s=27.4997 |
| Sections covered | 4 |
| Sections >= 3 | **YES** |
| Edits persisted (add/remove/save/load) | **YES** |

**VERIFIED**

---

## R-037 Iterate on excerpts

**Requirement:** 4×1.5 s excerpt time < 25% of full render time; grep for network imports.

| Metric | Value |
|--------|-------|
| Excerpt render time (4 × 1.5 s) | 0.2653 s |
| Full render time (30 s) | 1.8099 s |
| Ratio (excerpt / full) | 0.147 |
| Ratio < 0.25 | **YES** |
| Network imports in `mixer/excerpts.py` (socket, urllib, requests, http.client) | **NONE** |

**VERIFIED**

---

## R-038 Approve and apply to the whole song

**Requirement:** LUFS within 0.5 dB of −14, true_peak_db ≤ −1 dBTP, per-excerpt LUFS diff ≤ 0.5 dB, spectral distance ≤ 0.1.

| Metric | Value |
|--------|-------|
| Target LUFS | −14.0 |
| Achieved LUFS (master) | −13.977 |
| LUFS diff from target | 0.023 dB |
| LUFS within 0.5 dB | **YES** |
| True peak (dBTP) | −3.110 |
| True peak ≤ −1 dBTP | **YES** |

### Per-excerpt parity (excerpt render vs. full render slice)

| Excerpt | LUFS (excerpt) | LUFS (full slice) | Diff (dB) | Spectral distance | LUFS ≤ 0.5 | Spec ≤ 0.1 |
|---------|---------------|-------------------|-----------|-------------------|------------|------------|
| 0 (2.0–3.5 s) | −16.681 | −16.773 | 0.092 | 0.000000 | **YES** | **YES** |
| 1 (10.0–11.5 s) | −16.773 | −16.835 | 0.062 | 0.000000 | **YES** | **YES** |
| 2 (18.0–19.5 s) | −16.835 | −16.897 | 0.062 | 0.000000 | **YES** | **YES** |
| 3 (26.0–27.5 s) | −16.897 | −16.959 | 0.062 | 0.000000 | **YES** | **YES** |

| Aggregate | Result |
|-----------|--------|
| All per-excerpt LUFS diff ≤ 0.5 dB | **YES** |
| All per-excerpt spectral distance ≤ 0.1 | **YES** |

**VERIFIED**

---

## Summary

| Requirement | Status |
|-------------|--------|
| R-036 | **VERIFIED** |
| R-037 | **VERIFIED** |
| R-038 | **VERIFIED** |

All three requirements pass with the measured values above.
