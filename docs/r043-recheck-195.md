# R-043 independent re-check (wake 195)

Evaluator evidence only. This does NOT mark R-043 verified; the queen decides.

## 1. Test run (verbatim)
Command: `python -m pytest tests/test_state_r043.py tests/test_redo_r043.py -q`
Exit code: 0. Output: `10 passed in 3.72s` (second run, same result).
Scale: 2 s synthetic stems, 22050 Hz, 2 stems (per test_state_r043.py docstring).

## 2. What the tests cover
- `tests/test_state_r043.py` tests the CLI and state layer: `python -m mixer run [--plan]` re-render from `mix-plan.json`, reopen, and a second reopen (`test_a_reopen_rerender_is_sample_identical`, `test_a_second_reopen_is_stable`), plus `test_b_three_edits_survive_s...` (truncated in my read).
- Its docstring (lines 7-10) says persisted state is only `mix-plan.json`, the plan has per-track chain + gain_db and master.target_lufs, and there is NO pan field.
- `tests/test_redo_r043.py` exercises the EditManager undo/redo path.
- Menu bar and keyboard shortcuts: I found NO test for them. A grep for keydown/keyboard/QMenu/menubar/tkinter/shortcut in the product code found nothing relevant. The only hit was the word "menu" in `mixer/report.py` (also in build/lib), which is not a GUI menu.
- Stale comment: test_state_r043.py says EditManager has no redo. `mixer/edits.py` has `EditManager.redo` (line 440) and `Track redo` (line 348), so the comment is out of date.

## 3. Per-clause verdict
| Clause | Verdict | Evidence |
|---|---|---|
| Open stems, change 3 things, save, close, reopen: state identical | Partly covered | test_state_r043.py (reopen tests, test_b three-edit test). Pan is not in persisted state (docstring lines 7-10), so a pan change cannot be persisted. Mute/solo are mix-edit ops in `mixer/schemas/mix-edit.schema.json` (line 15) but I did not confirm they reach the plan. |
| Export mix.wav, master.wav, plan identical to CLI run | Partly covered | `run --plan` re-render is sample-identical in the state tests. Whether the GUI/File>Export path matches is not covered; there is no GUI. |
| Undo and redo from menu | NOT covered | No menu code or test found. |
| Undo and redo by keyboard shortcut | NOT covered | No keyboard code or test found. |
| Undo/redo engine | Covered | test_redo_r043.py passes; `mixer/edits.py` lines 339-356 and 440-455. |

## Gaps
- No GUI or menu layer exists in the repo for R-043 to test.
- Pan is missing from the persisted plan schema.
- Mute/solo persistence not confirmed.
