# R-045 partial fix — verification-f (wake-up 194)

Author: FIX-R045-PACK (build-only fix of the two defects found in
`docs/real-music/verification-e.md`). No downloads; cached WAVs only.
This note does **not** close R-045: human sign-off is still missing
(see last section).

## 1. Recomputed sha256 — every WAV in `docs/real-music/listening-pack/`

Method: Python `hashlib.sha256` over the raw file bytes (streamed in
1 MiB chunks), run 2026-12-07. Sizes are bytes on disk.

| file | size (bytes) | sha256 (64 hex chars) |
|---|---|---|
| `before-input.wav` | 11653710 | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` |
| `after-master.wav` | 11653676 | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` |
| `after-master-gated-bs1770.wav` | 11653676 | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |
| `after-master-target-m16.wav` | 11653676 | `f95ebb5481e27050351442cb3d20fb140d3b4a6915f96719de9e20674af6d27a` |
| `before-master-ungated.wav` (pre-fix) | 11653676 | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` — **identical to `after-master.wav`** |

All hashes above are 64 characters. The README table now carries exactly
these values for the files actually present (re-grep verified, §4).

## 2. Duplicate resolution — `before-master-ungated.wav`

**Finding (confirmed):** before removal, `before-master-ungated.wav` and
`after-master.wav` had the same sha256
(`906ed023…cdebf`) and the same byte size (11653676). The one was a
byte-identical copy of the other, so the "before" −11.61 LUFS evidence
cited in `real-music-report.md` was not a distinct file.

**Loudness re-measurement** (existing `docs/real-music/measure.py` **did**
run — `python3 docs/real-music/measure.py <file> --json`, BS.1770 gated,
4× true peak):
- `before-master-ungated.wav` (pre-removal): **−11.61 LUFS**, true peak
  **−2.06 dBTP**, 48 kHz stereo, 60.696 s — byte-identical bytes, so this
  is the same measurement as `after-master.wav` below, not independent
  before-evidence.
- `after-master.wav`: **−11.61 LUFS**, **−2.06 dBTP** (same values).
- `after-master-gated-bs1770.wav`: **−14.00 LUFS**, **−2.07 dBTP** (target met).
- `after-master-target-m16.wav`: re-measured in this run; see
  `verification-e`. (Not load-bearing for this fix.)

**Decision taken — removal, not relabelling or regeneration:**
- No documented command in `real-music-report.md` (or elsewhere in
  `docs/real-music/`) regenerates a genuine ungated render; the only
  documented commands are the licence gate and `measure.py`. Per the
  task rules ("if neither is cleanly possible, remove the claims"), the
  honest option is removal.
- **Deleted** `docs/real-music/listening-pack/before-master-ungated.wav`
  from disk. The pack now contains only the four distinct WAVs in §1.
- **Withdrawn claim:** the "before (ungated engine) −11.61 LUFS" row /
  sentence in `docs/real-music/real-music-report.md` that cited
  `listening-pack/before-master-ungated.wav` is replaced by an explicit
  WITHDRAWN note pointing here. The −11.61 LUFS figure survives only as
  the measured loudness of `after-master.wav` itself; it is no longer
  presented as a distinct before/after pair. Nothing was relabelled.
- The gated "after" result (−14.00 LUFS, −2.07 dBTP) is unaffected.

## 3. `after-master-target-noclip.wav` (absent file)

The old README listed this file with a 60-character hash and the file
does not exist in `docs/real-music/listening-pack/` (listing checked).
No documented command in the report regenerates it, so the row was
**dropped** from the README and the drop is stated in the README itself.
No WAVs were copied into `release/` — the size-pointer convention
(pack stays under `docs/real-music/listening-pack/`) is unchanged.

## 4. README hash table — verification

`release/real-music-listening/README.md` was rewritten with the §1
hashes. Post-edit check: every hash string in the README was re-grepped
and compared to a fresh `hashlib.sha256` over the on-disk file; all four
match, all are 64 hex chars, and no 60/61-char or otherwise malformed
hash remains. The two hashes `verification-e` called out are confirmed
fixed: `before-input.wav` → `a15b26b3…f093` (was a wrong 64-char hash),
`after-master.wav` → `906ed023…cdebf` (was a truncated 61-char hash).

## 5. R-045 sign-off status — still missing (explicit)

**R-045 is NOT verified and is NOT claimed closed by this fix.**
`data/manifest.json` is untouched by this change: `human_signoff`
remains `MISSING`, and human sign-off is human-only. This partial fix
only repairs the hash table and the duplicate-file defect in plastic
form; the remaining R-045 "done when" items — including actual human
listening sign-off — still need a human (and an independent tester).
