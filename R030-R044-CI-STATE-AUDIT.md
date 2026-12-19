# R-030 / R-044 CI State Audit — Read-Only Report

**Date:** 2026-12-19  
**Scope:** `.tyrell/CI.md`, `.tyrell/ci/` zip artifacts, `release/assets/`  
**Method:** Read-only local file inspection; no git push/pull; no downloads; no builds.  
**Test scale:** Small local files + one ~15 MB zip listing; no full CI re-run.

---

## 1. CI.md — Newest Runs (from `.tyrell/CI.md`, checked 2026-12-19T16:41:33+01:00)

### Newest macOS-app runs (only 3 exist in CI.md)

| Run ID | Status | Workflow | Commit | Time (UTC) | Link |
|--------|--------|----------|--------|------------|------|
| 50504943170 | pending/- | macOS app (R-044 native) | c63abc5 | 2026-12-19T15:28:01Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504943170> |
| 50504210324 | in_progress/- | macOS app (R-044 native) | 2d81763 | 2026-12-19T15:20:39Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504210324> |
| 50494004267 | completed/failure | macOS app (R-044 native) | 828f53f | 2026-12-19T13:37:32Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50494004267> |

### Newest package runs

| Run ID | Status | Workflow | Commit | Time (UTC) | Link |
|--------|--------|----------|--------|------------|------|
| 50505345207 | queued/- | Package | 834f390 | 2026-12-19T15:31:55Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50505345207> |
| 50504998730 | queued/- | Package | 66b0613 | 2026-12-19T15:28:36Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504998730> |
| 50504943164 | queued/- | Package | c63abc5 | 2026-12-19T15:28:01Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504943164> |
| 50504210308 | completed/failure | Package | 2d81763 | 2026-12-19T15:20:39Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50504210308> |
| 50499942772 | completed/success | Package | da27c90 | 2026-12-19T14:38:11Z | <https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/50499942772> |

**Observation:** No macOS-app run shows `completed/success`. The three macOS-app runs are pending, in_progress, and failure respectively. Two of the three newest package runs are still queued.

---

## 2. `mixer-0.2.0-macos.zip` analysis

### sha256 verification

```
$ sha256sum .tyrell/ci/mixer-0.2.0-macos.zip
3bb5c76dbb8ca3a39e3ea512e55e0a89cb6a4444cbf492878dc5bb8fdd948eff  .tyrell/ci/mixer-0.2.0-macos.zip

$ cat .tyrell/ci/mixer-0.2.0-macos.zip.sha256
3bb5c76dbb8ca3a39e3ea512e55e0a89cb6a4444cbf492878dc5bb8fdd948eff  mixer-0.2.0-macos.zip
```
The zip sha256 matches the `.sha256` sidecar file exactly. ✓

### Zip contents (every path)

| Type | Uncompressed Size | Compressed Size | Path |
|------|------------------|-----------------|------|
| DIR | 0 | 0 | MultitrackAIMixer.app/Contents/ |
| FILE | 1,038 | 1,038 | MultitrackAIMixer.app/Contents/Info.plist |
| DIR | 0 | 0 | MultitrackAIMixer.app/Contents/MacOS/ |
| FILE | 15,201,040 | 15,201,040 | MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer |
| DIR | 0 | 0 | MultitrackAIMixer.app/Contents/Resources/ |
| FILE | 755 | 755 | MultitrackAIMixer.app/Contents/Resources/README.txt |

- **Total uncompressed size:** 15,202,833 bytes (~14.5 MB)
- **File count:** 3 files (+ 4 directory entries)

### Binary magic — `Contents/MacOS/MultitrackAIMixer`

| Property | Value |
|----------|-------|
| First 4 bytes (raw) | `b'\xcf\xfa\xed\xfe'` (hex: `cffaedfe`) |
| Interpreted as little-endian uint32 | `0xfeedfacf` |
| Mach-O magic | **Mach-O 64-bit** (`feedfacf`), little-endian / x86_64 native |
| cputype (LE, offset 4) | `0x01000007` = **7** = `CPU_TYPE_X86_64` |
| cpusubtype (LE, offset 8) | `0x00000003` = `CPU_SUBTYPE_X86_64_ALL` |
| Inferred CPU | **x86_64** (not arm64) |

**Note:** The task spec mentions checking bytes 5-8 for CPU subtype: `0x0100000c` = ARM64 vs `0x01000007` = x86_64. The actual cputype read little-endian is `0x01000007`, confirming **x86_64**.

### Corroborating CI evidence

`smoke-cleanfolder.log` (`step12 clean-folder smoke`) explicitly states:

```
/.../MultitrackAIMixer: Mach-O 64-bit executable x86_64
```

And the smoke test passed:

```
clean-folder smoke: zip -> extract -> Mach-O -> --help -> server-ready (port 49185) OK
```

`smoke-2-nopython.log` confirms:

```
READY http://127.0.0.1:49181/ port=49181
GET / -> 200
page title OK: <title>Multitrack AI Mixer</title>
GET /api/session -> 200
{"status":"ok","version":"0.2.0","session":{...}}
exit_code=0
```

---

## 3. Old zip — `.tyrell/ci/MultitrackAIMixer-macos.zip`

- **File count:** 1 file (plus directories)
- **Path:** `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`
- **Size:** 573 bytes
- **Content:** A **bash script** (`#!/usr/bin/env bash`), NOT a Mach-O binary
- **First bytes:** `b'#!/u'` — shebang, not `feedfacf`/`cafebabe`
- **Binary magic check:** N/A — not a Mach-O binary; no cputype/cpusubtype to read

---

## 4. Cross-check: CI zip vs release zip

| Artifact | Path | sha256 |
|----------|------|--------|
| CI artifact | `.tyrell/ci/mixer-0.2.0-macos.zip` | `3bb5c76dbb8ca3a39e3ea512e55e0a89cb6a4444cbf492878dc5bb8fdd948eff` |
| Release asset | `release/assets/mixer-0.2.0-macos.zip` | `a1072ea94a32f5d8e344d911f0cda67be9c182b536dadc07c04801e0836fc18a` |

**Result:** The bytes are **different** (sha256 mismatch). ✗

**Note on `release/assets/mixer-0.2.0-macos-x86_64.zip`:** This file does **not exist** in `release/assets/`. The directory contains `mixer-0.2.0-macos.zip` (no `-x86_64` suffix) and older `mixer-0.1.1-macos.zip`. So the requested x86_64-named release asset cannot be sha256-compared.

---

## 5. Arm64 macOS-app success check

**Question:** Does any CI evidence show an arm64 macOS-app run succeeded with smoke logs (READY / GET / 200 / API 200) on an Apple-silicon runner?

**Answer: No.**

- No macOS-app run in CI.md shows `completed/success` (the three are: pending, in_progress, failure).
- The successful clean-folder smoke log (`smoke-cleanfolder.log`) explicitly identifies the binary as **Mach-O 64-bit executable x86_64** — not arm64.
- `smoke-2-nopython.log` shows READY/GET 200/API 200, but the corresponding binary is x86_64, not arm64.
- There is **no evidence** of an arm64 macOS-app run succeeding with smoke logs on an Apple-silicon runner.

---

## Requirements status

| ID | Status | Note |
|----|--------|------|
| R-030 | done | CI state audit: macOS-app runs listed (none green); package runs listed; run statuses recorded newest-first |
| R-044 | done | Binary magic + CPU inferred (x86_64 Mach-O 64-bit for new zip; old zip is a bash script); no arm64 macOS-app success with smoke logs on Apple silicon; CI zip ≠ release zip (sha256 mismatch; `mixer-0.2.0-macos-x86_64.zip` absent from release/assets/) |
