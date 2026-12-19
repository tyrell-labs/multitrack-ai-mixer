
## 2026-12-08 — Wake-up 275
- R-047 narrowed to a single stale label: shipped `mixer/engine.py:450` already gates (BS.1770-4), but `mixer/__main__.py run_render` lines 138/140 still wrote `k-weighting-lite (not BS.1770 gated)`. Two prior build runs audited read-only and expired pre-edit; fix3 is a 3-edit micro-task (label + gate params record + one proof test) with a single real rerun. Per-track ungated balance (`engine._lufs/compute_balance`) stays out of scope and is documented, not changed. R-030 formula re-stamp (51f81001...) confirmed committed; independent re-verify running in parallel.

## 2026-12-07 — R-047 fix3: stale loudness label in shipped path (not redesigned)
- Fix: `mixer/__main__.py` `run_render` only (lines 138/140): `loudness_model` top-level + `master.loudness_model` changed from `k-weighting-lite (not BS.1770 gated)` to `ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)`. `mixer/engine.py` untouched (already gated at `master_mix` via `mixer.descriptors.bs1770_integrated_lufs`).
- Gate params verified against code (not the brief's -20 LU): `mixer/descriptors.py:bs1770_integrated_lufs` and `docs/real-music/measure.py:integrated_lufs` use 400 ms blocks (75% overlap, 100 ms step), absolute gate -70 LUFS, relative gate -10 LU below ungated mean. The task brief stated -20 LU relative; that does not match the shipped code, so -10 LU is recorded here as the actual value. Changing it to -20 would be a redesign, out of scope for R-047.
- Mix-plan extension fields: not added to `run_render` output (would require touching `__main__` beyond lines 138/140 and risks `validate_mix_plan`/schema drift); this DECISIONS entry + `docs/verification/r047-build-note.md` are the record per the brief's "and/or".
- Out of scope (documented, not fixed): per-track ungated balance in `compute_balance` still uses ungated band shares (engine.py) — that is separate from master gating and unchanged by R-047.
- Release assets untouched: `release/listening-pack/after-master.wav` not modified.
- 2026-12-08 R-047 wrap-up scope waiver: shipped run path (`mixer/__main__.py` + engine) emits `ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)` label; residual `k-weighting-lite` strings in `mixer/profiles.py` docstring and `mixer/schemas/profile.schema.json` description are descriptive only, not emitted in mix-plan/master outputs, left unchanged to avoid schema drift.

## 2026-12-08 — R-044 label fix (macos-13 -> macos-15-intel)
- `macos-13` was removed 2025-12-08 per research/r044-deckard-check-316.md; `macos-15-intel` stays in the Intel hosted pool (separate from queued arm64 `macos-latest`) while valid, and an Intel Mach-O bundle still satisfies arch-neutral R-044. Reversal: switch `runs-on` back to the chosen label.

## 2026-12-19 — R-044 arm64 CI fix: zip-name mismatch between make_app.py and workflow
- **Cause**: `tools/make_app.py` emitted `mixer-<version>-macos.zip` (no arch suffix), while the workflow matrix expects `mixer-<version>-macos-<arch>.zip` (`zip_suffix: x86_64` / `arm64`). The x86_64 leg passed (Intel runner, pre-matrix run or implicit match), but the arm64 leg (run 50474414090) failed at the Evidence step looking for `mixer-0.2.0-macos-arm64.zip`.
- **Fix**: `tools/make_app.py:221` — use existing `_arch()` helper: `zip_name = f"mixer-{version}-macos-{_arch()}.zip"`. The `_arch()` returns `x86_64` / `arm64` / `universal` matching the workflow's `zip_suffix` values exactly.
- **Scope**: CI only — no product code, no UI, no other workflows. Minimal one-line change.
- **Reverse**: `git checkout HEAD -- tools/make_app.py` (restores `mixer-{version}-macos.zip`; then workflow would need to drop `${{ matrix.zip_suffix }}` from the ZIP path).

## 2026-12-19 — ci-fix8-runner-arm64 (R-044)
- Changed arm64 matrix leg runner in `.github/workflows/macos-app.yml` from `macos-14` to `macos-latest`.
- Rationale: `macos-14` label was removed/unavailable on GitHub Actions (CI.md shows all recent runs completed/cancelled immediately, consistent with unavailable runner).
- To revert: change line 54 back to `runner: macos-14` and header comment back to `# ci-fix7-retrigger`.
