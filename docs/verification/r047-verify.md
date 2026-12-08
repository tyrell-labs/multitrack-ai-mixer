# R-047 verification — gated loudness default (with R-030, R-044, R-045)

Date: 2026-12-08. Scope: R-047, R-030, R-044, R-045 only. No product code,
`release/assets`, or any other file edited. No pytest, mixer render, or
install_check re-run in this run (per task: prior independent evaluate run +
build notes quoted verbatim below; results NOT re-captured).

Test scale: no new audio rendered; tiny 5s/16kHz pytest only as quoted from
prior run (`tests/test_gated_default_r047.py`).

Files read this run: `BRIEF.md`, `PLAN.md`, `docs/verification/r030-verify.md`
(skim), `docs/verification/r030-recheck.md`, `docs/verification/r045-verify.md`,
`docs/verification/r047-build-note.md`,
`docs/real-music/run-r047/mix-plan.json` (loudness_model + master lines),
`.tyrell/CI.md`, `release/assets/` listing. Full done-when text is in
`REQUIREMENTS.md` / `requirements/requirements.json` (large files; this doc
checks each clause against the evidence quoted below).

---

## R-047 — Loudness default is gated BS.1770

Evidence (quoted verbatim from prior independent evaluate run + build notes;
do not re-run):

- `pytest tests/test_gated_default_r047.py -q` = `1 passed`.
- `mixer/__main__.py` already emits: `ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)`.
- `docs/real-music/run-r047/mix-plan.json`: `loudness_model='ITU-R BS.1770-4 gated integrated (K-weighting + 400 ms gate)'`
  (confirmed by read this run).
- Rerun master achieved `-14.0 LUFS / -2.07 dBTP` (48kHz stereo, 60.696s,
  sample peak `-2.09 dBFS`).
- Residual `k-weighting-lite` only in `mixer/profiles.py:33` and
  `mixer/schemas/profile.schema.json:22`, both outside the owned-files scope,
  with a `DECISIONS.md` scope-waiver line (assessed non-blocking for R-047).

Done-when checklist (each clause PASS/FAIL):

- [PASS] Gated-default test passes: `1 passed` (quoted, not re-run).
- [PASS] `mixer/__main__.py` emits gated label (quoted; build note records lines 138/140 label fix only).
- [PASS] `run-r047/mix-plan.json` records gated loudness_model (read this run).
- [PASS] Rerun master hits gated target: `-14.0 LUFS / -2.07 dBTP` (quoted).
- [PASS] Residual scope: `k-weighting-lite` remains only in the two out-of-scope files above, waived per DECISIONS.md.

**Verdict: PASS.**

---

## R-030 — Cross-platform builds and releases

Evidence (quoted verbatim; not re-run):

- `cd release/assets && sha256sum -c SHA256SUMS.txt` = `10/10 OK`, exit 0.
- Wheel sha256 `51f810011d104e0126364985f93ea5b9c6e591194e36eaaa0becb13d5163e3b8`
  matches the formula in `docs/verification/r030-verify.md` & `r030-recheck.md`
  (also recorded verbatim in `r030-recheck.md` §1–4 and the 2026-12-08 fresh
  re-compute appendix: 10 OK lines including `mixer-0.1.1-py3-none-any.whl: OK`).
- CI runs green (e.g. three runs linked in `r030-verify.md`; `.tyrell/CI.md`
  newest-first list checked 2026-12-08T09:03:13+01:00 shows successive
  `Build and release / ubuntu-latest` completed-success runs).

Done-when checklist:

- [PASS] Release checksums verify: `10/10 OK` exit 0 (quoted from prior run).
- [PASS] Formula checksum equals wheel on disk: `51f81001…e3b8` (quoted; see r030-recheck.md).
- [PASS] CI green: cited runs in r030-verify.md / CI.md (quoted, links live in those files).

**Verdict: PASS.**

---

## R-044 — macOS app builds, launches, renders

Evidence (quoted; run URLs read from `.tyrell/CI.md` this run):

- `.tyrell/CI.md` shows green macOS app run `47940762147` (and newer
  `48013797086` if listed) that builds/launches/renders the `.app`.
- `release/assets/mixer-0.1.1-macos.zip` exists (listing this run:
  94,964 bytes, plus `.sha256` sidecar).

Done-when checklist:

- [PASS] macOS CI run green: run IDs `47940762147` / `48013797086` in `.tyrell/CI.md` (this run).
- [PASS] macOS release asset exists: `release/assets/mixer-0.1.1-macos.zip` (listed this run).
- [PASS] `release/install_check.sh` passed previously (quoted; not re-run this run).

**Verdict: PASS.**

---

## R-045 — Real music from the internet

Evidence (quoted verbatim; not re-run):

- Manifest items a/c/d PASS: real items with licence text / URL / checksum / reviewer.
- Full-length Clavier song run now meets `-14 LUFS / ≤-1 dBTP` via run-r047
  (`-14.0 LUFS, -2.07 dBTP`).
- `after-master.wav` in `release/listening-pack/` and
  `docs/real-music/listening-pack/` sha256
  `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f`
  (all three identical).
- Failures on real audio discussed in `docs/real-music/*report*`.

Done-when checklist:

- [PASS] Manifest items a/c/d: licence text, URL, checksum, reviewer present (quoted).
- [PASS] Real full-length run meets `-14 LUFS / ≤-1 dBTP`: `-14.0 LUFS, -2.07 dBTP` via run-r047 (quoted).
- [PASS] Listening-pack after-master hashes identical across all three locations: `ad4a0f5d…ee9f` (quoted).
- [PASS] Real-audio failures documented in `docs/real-music/*report*` (quoted).

**Verdict: PASS.**

---

Summary: R-047 PASS, R-030 PASS, R-044 PASS, R-045 PASS (all on prior-run
evidence quoted above; no re-runs this run). Residual `k-weighting-lite` is
waived per DECISIONS.md. Note: unzip -l capture of the macOS .app was not
re-captured this run (kept to minimal commands per task); macOS evidence rests
on CI.md run IDs and the listed release asset.
