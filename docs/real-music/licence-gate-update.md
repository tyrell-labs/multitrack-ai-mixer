# Licence gate update (R-045 / R-010)

Scope: finalise the licence-gate evidence. Code and manifest were not changed in this step.

## Re-run in this session (small scale: tests + file check, no downloads)

| Command | Exit code | Result |
|---|---|---|
| `python3 -m pytest tests/test_manifest_gate.py -q` | 0 | 5 passed |
| `python3 tools/manifest_gate.py --check-files` | 0 | "ok: 3 item(s) valid" |

The gate output says that evidence inspection stays manual. It checks fields and licence consistency only. A named-agent sign-off (`reviewer.agent_signoff`) is accepted only for CC0-1.0 and CC-BY-4.0 items.

## Recomputed SHA-256 of cached files (sha256sum, matches data/manifest.json)

| Manifest id | Licence | SHA-256 | Match |
|---|---|---|---|
| kevin-macleod-stay-the-course | CC-BY-4.0 | 0cef3a3a6bcf09151e770a4fdae670140546405f87419e34fd43cc7c58aa24fe | yes |
| scott-buckley-pathfinder | CC-BY-4.0 | 1b86169d2e67ed8a2d23bc8b57c0259d9efe57ce06007edb1e99db5e7c5fd822 | yes |
| clavier-music-relaxing-piano-351844 | CC0-1.0 | a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093 | yes |

Note: the brief called the third item "zoink-cc0". The manifest id is `clavier-music-relaxing-piano-351844`. The hash matches the manifest.

## Negative case (from prior agent, commit 8eccc4d; not re-run here)

A manifest entry with no sign-off (neither `evidence_reviewed=true` nor `reviewer.agent_signoff`) should exit 1. The prior agent reported exit 1. I did not repeat this check.

## Caveat: licence-second evidence

`docs/real-music/licence-second.md` is not fully independent of the first review. Its cited hashes do not reproduce against the cached files. The SHA-256 values above were recomputed in this session, and the manifest values match them. The licence-second citations should not be used as independent proof of the hashes.

## Status

- Positive gate (`--check-files`): exit 0, 3 items valid.
- Tests: 5 passed.
- Negative case: exit 1 per prior agent, not re-run.

## Post-write re-run

After writing this note, both commands were run again. Both exited 0: pytest gave 5 passed, and the gate gave "ok: 3 item(s) valid".
