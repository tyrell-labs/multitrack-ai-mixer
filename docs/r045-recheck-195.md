# R-045 independent re-check (wake 195)

Evaluator evidence only. R-045 is NOT claimed verified. Human sign-off is still missing.

## 1. Pack and README (from verification-f.md, wake 194)
- `before-master-ungated.wav` is absent from `docs/real-music/listening-pack/`. Confirmed: the directory lists only 4 files.
- Hashes (recomputed with hashlib.sha256 inline, 2026-12-07 run) match the 4 WAVs in `release/real-music-listening/README.md`, all 4 values identical:
  - before-input.wav a15b26b3...f093
  - after-master.wav 906ed023...cdebf
  - after-master-gated-bs1770.wav ad4a0f5d...8ee9f
  - after-master-target-m16.wav f95ebb54...6d27a
- WITHDRAWN note present: `docs/real-music/real-music-report.md` line 56.

## 2. Gate
Command (from verification-e): `python3 tools/manifest_gate.py --validate-only --check-files`
Exit code: 0. Output: `ok: 3 item(s) valid; Evidence inspection remains manual...`
Note: the brief names `data/scripts/manifest_gate.py`, which does not exist. The gate is at `tools/manifest_gate.py`.

## 3. Remaining blocker: human sign-off
`data/manifest.json` items (`human_signoff` values read from disk):
- kevin-macleod-stay-the-course: None
- scott-buckley-pathfinder: None
- clavier-music-relaxing-piano-351844: None
Per the gate output, evidence_url review and licence applicability need a human before evidence_reviewed=true. Nothing else machine-checkable is outstanding.

## 4. Verdict per clause
- Machine: pack cleanup (pass), README hashes (pass), WITHDRAWN note (pass), gate exit 0 (pass).
- Human: sign-off missing (fail, not closable by machine).
- R-045: not verified.
