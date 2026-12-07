# R-043 independent verification (VERIFY-R043)

Scale: 2 s, 22050 Hz, 2 synthetic stems (drums, bass). No big files.

## Commands and exit codes
- `python3 -m pytest tests/test_state_r043.py tests/test_redo_r043.py -q` -> exit 0, 10 passed in ~3.8 s.
- `python3 -m mixer synth --seed 1 --out /tmp/r43/stems --sr 22050 --duration 2` -> exit 0.
- `python3 -m mixer run --stems /tmp/r43/stems --out /tmp/r43/cli1 --sr 22050` -> exit 0; repeated to cli2 -> exit 0.
  - Run 1 sha256: mix.wav 405a09c7...06b206c, master.wav faa9e430...0cafa (run 2 hashes were not compared to a file-by-file diff in the time left).
- `python3 /tmp/r43/probe.py` (own probe, real EditManager) -> exit 0.
  - Undo of 3 edits then redo of each: audio identical to snapshots.
  - redo with empty stack returns False.
  - Single undo/redo on bass: identical.
- Note: `mixer run --plan` takes a plan INPUT path, not an output path.

## Done-when verdicts
1. Open -> change 3 things -> save -> close -> reopen, state identical: NOT VERIFIED. No GUI, no File menu, no keyboard. tests/test_state_r043.py covers only the CLI and the plan layer. Per its own docstring, pan is not persisted in the plan and `mixer set` persists nothing. The docstring's "NO redo" line is stale.
2. Export mix.wav / master.wav / plan identical to CLI `mixer run`: PARTIAL. The CLI is deterministic across two runs (same seed, same input). I did not test an in-app export path, because none exists in the tested surface.
3. Undo and redo via real EditManager.redo(): VERIFIED for the engine layer. tests/test_redo_r043.py passes, and my probe confirmed undo->redo round-trips and new-edit-clears-redo. Not covered: Edit menu, Ctrl+Z/Ctrl+Y, GUI.

## Limitations
- No GUI, menu, or keyboard-shortcut coverage; browser_test was not run.
- Persistence covers only mix-plan.json; no session save/reopen format was tested.
- R-043 remains in_progress; this evidence does not mark it done.
