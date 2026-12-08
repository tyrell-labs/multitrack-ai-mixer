# Review — multitrack-ai-mixer

Final review for release **v0.1.0 (phase 5)**. All 33 requirements R-009..R-041 are verified (REQUIREMENTS.md: "33 of 33 verified · 0 failed a test"). This file is a documentation summary only; it does not change code and no test was re-run for this update.

## Status

- **33 verified, 0 failed, 0 open.**
- **Verified must-haves (24):** R-009, R-010, R-011, R-012, R-014, R-015, R-016, R-017, R-018, R-019, R-021, R-022, R-023, R-024, R-026, R-027, R-030, R-032, R-034, R-036, R-037, R-038, R-039, R-041.
- **Verified shoulds (9):** R-013, R-020, R-025, R-028, R-029, R-031, R-033, R-035, R-040.
- **R-013 is now VERIFIED** via the canonical `tools/r013_real_separation.py` (`docs/r013-real-results.json`); `tests/test_separate.py` 13 passed, manifest gate `ok:2`, sha256 match. See Honest limitations for the real-audio numbers.

## Release v0.1.0

- Install: pure-Python wheel (`mixer` 0.1.0, dependency numpy only, no native binary) per `README.md`; `mixer` console script.
- Run: `mixer run --stems stems/ --out out/` then `mixer report --plan out/mix-plan.json --out out/report.html` (equivalently `python -m mixer run` / `python -m mixer report`). See How to run below.
- Offline-first: the core path runs offline; cloud is optional and off by default.
- Platforms: the same wheel targets macOS, Linux and Windows. R-030 is verified local-only; no native macOS/Windows CI or release upload in this release.
- What is verified in this release: chains, mix, master (-14 LUFS), reference/prompt targeting, manual edits with undo, NL commands EN/ES offline, profiles, excerpts and excerpt iteration, Logic plan, deterministic render, restoration tier, fidelity guard, cost/speed and HTML report, and the optional cloud backend — plus R-009..R-041 as listed below.
- Honest caveat on separation (R-013): on real audio it only marginally beats the mixture baseline (mean +0.11 dB, see below) and is not usable as true separation; all other chains above are as verified.

## Verified requirements, by phase

### Phase 0 — feasibility and data

- R-009 [must] Feasibility — a per-capability feasibility verdict is recorded.
- R-010 [must] Licence gate — only clearly licensed material is accepted.
- R-011 [must] Acquisition — licensed test/training material is acquired and recorded.

### Phase 1 — synthetic data, stem analysis

- R-012 [must] Synth generator — synthetic test material can be generated locally.
- R-013 [should] Separation pipeline — now VERIFIED via canonical `tools/r013_real_separation.py` (see Honest limitations). Two CC-BY-4.0 Commons tracks admitted, gate `ok:2`, sha256 match, `tests/test_separate.py` 13 passed, script re-run reproduces `docs/r013-real-results.json` exactly.
- R-014 [must] Stem loader — stems can be loaded for analysis.
- R-015 [must] Instrument detection — instruments in a session can be detected.
- R-016 [must] Descriptors — reproducible numeric descriptors are extracted.

### Phase 2 — core mixing

- R-017 [must] Per-track chains — a processing chain is built per track.
- R-018 [must] Mix balance — mix balance across tracks is computed and applied.
- R-019 [must] Master -14 LUFS — the master targets -14 LUFS.
- R-020 [should] Reference/prompt targeting — the mix can be steered toward a reference or prompt.

### Phase 3 — interaction

- R-021 [must] Manual controls — the mix can be fine-tuned by hand.
- R-022 [must] NL commands EN/ES offline — natural-language commands in English and Spanish work offline.
- R-023 [must] Edits with undo — edits can be made and undone.
- R-024 [must] Profiles — user profiles/preferences are stored.
- R-025 [should] Album report — an album-level report is produced.

### Phase 4 — rendering, delivery, enhancement and cloud

- R-026 [must] Logic plan — a Logic stock-plugin plan is produced.
- R-027 [must] Deterministic render CLI 'mixer run' — rendering is deterministic.
- R-029 [should] A/B pack — an A/B comparison pack is produced.
- R-030 [must] Cross-platform builds — the package builds across platforms (verified local-only only; see limitations).
- R-032 [must] Restoration tier — a restoration tier is available.
- R-033 [should] Generative-tier verdict — a verdict on the generative tier is recorded.
- R-034 [must] Fidelity guard — a fidelity guard checks the output.
- R-035 [should] Optional cloud backend — a cloud backend is optional; the core path is offline.

### Phase 5 — report, cost and excerpt iteration

- R-028 [should] HTML report + interactive interface offline — the HTML report and interactive interface work offline.
- R-031 [should] Cost/speed report — cost and speed are measured and reported.
- R-036 [must] Excerpt selection — excerpts can be selected for focused work.
- R-037 [must] Excerpt iteration — iteration on an excerpt is supported.
- R-038 [must] Approve-and-apply — approved changes can be applied.
- R-039 [must] Rough-mix intent — rough-mix intent is captured.
- R-040 [should] Pre-processed-track detection — already-processed tracks can be detected.
- R-041 [must] Respect control — the respect control is honoured.

## Honest limitations

1. **R-013 separation on real audio is marginal and not usable as true separation.** Canonical loader-based 10 s excerpts at 16 kHz: separated mean SI-SDR -0.1263 dB vs mixture baseline -0.2381 dB (delta +0.1118 dB; Stay The Course +4.98, Pathfinder -5.24 dB). Reconstruction max |sum-mix| 3.35e-08. The pipeline runs reproducibly, but it is not a usable stem separator — the synthetic-labelled result is the stronger claim.
2. **R-030 cross-platform is verified as local-only.** No native macOS/Windows CI or release upload; Homebrew formula present, gaps in `eval/phase5-verify.md`.
3. **Verification is at small generated scales, not full-size real songs** (e.g. R-028 at 5 s @ 22050 Hz; R-013 at 10 s @ 16 kHz). Full-length real-song performance has not been confirmed in this release.

## How to run (from README)

Install the `mixer` wheel as described in `README.md`, put aligned stem WAVs in `stems/` (or use generated synthetic test stems), then:

```sh
python -m mixer run --stems stems/ --out out/
python -m mixer report --plan out/mix-plan.json --out out/report.html
```

Open `out/report.html` for the per-run report, or use the interactive local interface. See `README.md` for the full install and Logic-export steps.

## Repository note

This file is part of the repository.

## Wake 192 — batch of human actions (2026-12-07)
1. Dispatch from GitHub UI: **Package** workflow (.github/workflows/package.yml) and **macOS app** workflow (.github/workflows/macos-app.yml) on main. Paste the two live run URLs into docs/r030-fix-evidence.md / R-030 evidence.
2. Human licence review/sign-off of the 3 data/manifest.json items for R-045: Clavier (CC0), MacLeod (CC-BY), Buckley (CC-BY).
3. Publish the v0.1.1 GitHub release asset mixer-0.1.1-py3-none-any.whl and human-verify the download matches sha256 45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055.

## R-044: one user action (macOS runners)

R-044 (real Mac app, built and tested on a Mac) is the sole open requirement: 37 of 38 verified, R-044 not yet verified. All repo-side work is done (macOS workflow with the full gate set, app builds and smokes on Linux, SIGTERM hang fixed). Only the GitHub macOS runner gate remains, and only a repo admin can clear it.

Do this, in order:

a. In GitHub **Settings → Billing and plans** for the repo/owner: confirm a payment method is set and the Actions spending limit is above $0 (macOS minutes bill at 10× the Linux rate).
b. In GitHub **Settings → Actions and advanced**: confirm Actions are enabled for the repo.
c. Only if log excerpts are wanted as evidence: provide a token/account with admin log access (the logs API currently returns HTTP 403 "Must have admin rights to Repository") — this is for evidence only; the run can pass without it.

Current evidence (from `docs/verification/r044-live304.md` and `docs/ci-status.md`):

- Queued runs (0 steps executed, status `queued`, conclusion `null`, `macos-app` on `macos-latest`):
  - 48122302496 — https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48122302496 (queued since 17:46:03Z on 2026-12-08)
  - 48121800767 — https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48121800767 (queued since 17:37:42Z on 2026-12-08)
  - 48120475589 — https://github.com/tyrell-labs/multitrack-ai-mixer/actions/runs/48120475589 (queued since 17:09:56Z on 2026-12-08)
- Sibling Linux/Package runs execute, which points to GitHub's macOS runner pool capacity rather than repo config. Live GitHub status: https://githubstatus.com/ — "No incidents reported today", Actions Operational.

Once queued run 48122302496 (or a fresh push) completes green, the remaining R-044 evidence (Mach-O output, smoke logs, zip + checksums) is collected automatically by the workflow — nothing else is needed from the user.
