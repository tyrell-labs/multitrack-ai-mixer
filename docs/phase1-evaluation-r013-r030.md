# Phase-1 evaluation — R-013, R-030, R-014 (offline, tiny fixtures only)

- Scope: R-013, R-030, R-014 only. No network, no bulk downloads, no product-code edits.
- Test scale: tiny generated fixtures only — 2.0 s @ 16 kHz mono WAV (32,000 frames) + a text-bytes "bad" WAV, in /tmp/eval-fx/ (not committed). No full-size run (releases/downloads would need network).
- Date / HEAD: checked on disk in /work at evaluation time (git log head 0bf4438 at start).

## Verdicts

| Req | Verdict | Reason |
|---|---|---|
| R-013 Separation pipeline — "for free-licence songs, tagged 'separated', with quality numbers" | **FAIL (missing evidence)** | No separation code, no free-licence songs, no "separated" tags, no quality numbers (SDR/SISDR/etc.) on disk. See below. |
| R-030 Cross-platform builds/releases — "macOS, Linux, Windows, checksums, Homebrew formula; one batched approval per phase" | **FAIL (partial only)** | Workflow + smoke script exist, but no built artefacts/checksums on disk, no Homebrew formula (explicitly deferred in workflow), no smoke run evidence / no multi-OS run evidence. |
| R-014 Stem loader — "mixed formats and rates, clear error naming the bad file" | **PASS (re-confirmed, tiny scale)** | 2 s/16 kHz mono loads; bad + missing files raise InvalidAudioFileError naming the file. Already verified upstream; re-confirmed here. |

## R-013 — FAIL: missing evidence (honest)

Exact checks run (offline):

```
$ ls mixer/                       # __init__.py __main__.py descriptors.py detect.py loader.py synth.py
$ grep -rni "separat|demucs|spleeter|open.unmix|musdb|SISDR|separ" mixer/ tools/ tests/ data/*.py
mixer/detect.py:56:      (``and``, not ``or``): ``low`` alone separates the probe data, while
mixer/detect.py:182:    # separator (0.0005 sits inside the >40x gap) and presence only
# -> only unrelated word "separates/separator" in detect comments; no separation pipeline
$ cat data/manifest.json          # {"version":1, "policy":"...No items are admitted yet...", "items":[]}
$ ls data/cache                   # No such file or directory
$ find . -iname "*separ*" -o -iname "*demucs*" -o -iname "*stems*"   # (no separation/stem artefacts)
```

What is absent:
1. No separation module/function/CLI (e.g. no `mixer/separate.py`, no Demucs/Spleeter/Open-UnMix wrapper, no dependency in pyproject.toml).
2. No free-licence songs in repo (manifest items=[], no data/cache/, no audio files beyond generated fixtures).
3. No "separated" tagging/provenance and no quality numbers (no SDR, SI-SDR, SIR, SAR, or any numeric quality report) anywhere in code/tests/docs (grep above; docs mention separation only as future spec in requirements/inputs/.../spec.md).
4. REQUIREMENTS.md itself marks R-013 `in_progress`, not done/verified.

Raw output (verbatim, this run):
```
mixer/detect.py:56:      (``and``, not ``or``): ``low`` alone separates the probe data, while
mixer/detect.py:182:    # separator (0.0005 sits inside the >40x gap) and presence only
{ "version": 1, "policy": "...No items are admitted yet; R-010 gate only.", "items": [] }
ls: cannot access 'data/cache': No such file or directory
```

Fix instruction: implement a separation pipeline (choose a free-licence model, record its licence in LICENSES.md), run it on at least one manifest-admitted free-licence song, emit stems tagged `provenance: "separated"` (never ground truth) plus numeric quality metrics (e.g. SI-SDR vs. reference where available), and commit that evidence. Cannot pass without network/model weights — so not fabricable offline with tiny fixtures.

## R-030 — FAIL: partial presence, missing artefacts/formula/smoke evidence

Present on disk:
- `.github/workflows/package.yml` — Linux/macOS/Windows matrix, universal wheel, per-platform bundle, SHA-256 sidecars, fresh-venv install + `mixer --help` smoke. Header explicitly states what it does NOT do.
- `tools/ci_smoke.sh` — stdlib+numpy smoke: `--help`, `synth --seed 1`, `info`, `detect`, determinism diff, `manifest_gate.py --validate-only`.
- `pyproject.toml` — pure-Python package (name mixer).

Absent / not evidenced:
```
$ find . \( -name "*.whl" -o -name "*.zip" -o -name "*.sha256" -o -name "*.rb" -o -iname "*homebrew*" \) -print
# (no output — no artefacts, no checksums, no formula)
$ ls dist        # No such file or directory
$ grep -i "homebrew" .github/workflows/package.yml
#   - no Homebrew formula (follow-up)
#   "Homebrew formula and native-binary releases are follow-ups."
```
1. No built wheel/bundles/checksum files in repo (expected: CI artifacts, but none evidenced here — no CI run logs, release, or local build output).
2. **No Homebrew formula** (no `.rb`, no formula file) — workflow says it is a follow-up, so the "Homebrew formula" clause of R-030's done-when is unmet.
3. No smoke evidence: `tools/ci_smoke.sh` was **not executed** in this evaluation (would `pip install -e .` and write to /tmp; skipped per tiny-fixture/offline/no-edit instruction and time limit). No CI run IDs or logs on disk. Only Linux could be probed here anyway — macOS/Windows legs are unproven locally.
4. REQUIREMENTS.md marks R-030 `in_progress` (phase 1 covers only "the packaging part of R-030" per docs/phase1-contract.md).

Fix instruction: (a) run `bash tools/ci_smoke.sh` + `python3 -m build` locally, commit or attach the wheel + `*.sha256` and their verification (`sha256sum -c`); (b) add and test the Homebrew formula (or, if descoped, formally change R-030 — not by editing REQUIREMENTS.md here); (c) attach CI run evidence for all three OS legs. Re-evaluate after.

## R-014 — PASS (re-confirmed at tiny scale; limits noted)

Exact command (offline, generated fixture):
```python
# 2.0s @16kHz mono 16-bit WAV written with stdlib wave to /tmp/eval-fx/good.wav
# /tmp/eval-fx/bad_stem.wav = b"not a wav at all"
from mixer import load_stem
s = load_stem("/tmp/eval-fx/good.wav", target_sr=None)
load_stem("/tmp/eval-fx/bad_stem.wav")   # expect error naming file
load_stem("/tmp/eval-fx/nope.wav")       # expect error naming file
```

Raw output (verbatim):
```
GOOD sr=16000 ch=1 shape=(32000, 1) dur=2.0
BAD exc=InvalidAudioFileError msg=Invalid audio file '/tmp/eval-fx/bad_stem.wav': file does not start with RIFF id names_file=True
MISSING exc=InvalidAudioFileError msg=Invalid audio file '/tmp/eval-fx/nope.wav': file not found names_file=True
$ python3 -m pytest tests/test_loader.py -q
.....s.  [100%]
6 passed, 1 skipped in 0.14s
```
Code read: `mixer/loader.py` — `InvalidAudioFileError`/`UnsupportedFormatError` (subclasses of `MixerError`); every loader error message contains the path as passed in (per docs/phase1-contract.md §2/§5); RIFF check produces the "does not start with RIFF id" message above. Mixed formats/rates were already evidenced upstream (1 s 16 kHz mono + 48 kHz stereo/24-bit, resampling to 22050 with provenance) — not re-run here beyond the 16 kHz case + test suite.

## Limits
- No network, no downloads, no model weights, no CI/GitHub access — R-013 quality numbers and R-030 multi-OS/Homebrew/release evidence cannot be produced or verified offline; absence on disk is reported, not assumed present.
- R-014 re-confirmation is tiny-scale only (2 s/16 kHz mono; + existing pytest suite). Full mixed-format matrix (AIFF/FLAC/MP3, 24-bit, resampling) relies on the prior loader-eval verification cited in REQUIREMENTS.md, not re-run here.
- R-030: workflow/smoke files read, not executed; local Linux-only environment in any case.
- No product code or REQUIREMENTS.md edited; only this file added. Fixtures were in /tmp, not committed.

## Errata — R-013 SI-SDR zero-check fix (appended)

The R-013 verdict above ("FAIL: missing evidence") predates the separation
pipeline. Since then `mixer/separate.py` was implemented and a test–code
mismatch was fixed by a minimal 2-line reorder in `si_sdr()`: the
projection-zero check (`num <= 0` → `-inf`) now runs before the
residual-zero check (`den <= 0` → `+inf`), so a zero estimate returns
`-inf` (rejected) rather than `+inf`, per the documented semantics
(+inf when residual is exactly zero, -inf when projection is zero).
Verified edges: `si_sdr(zeros, ref)` is `-inf`; `si_sdr(ref, ref)` is
`+inf`. Only `mixer/separate.py`, `docs/separation.md` and this errata
were touched; no tests, manifests or requirements were edited.

Final green numbers (verbatim, tiny scale only — 2.0 s @ 16 kHz,
seeds 0–2, the test suite's own scale; no larger run):

```
$ python3 -m pytest tests/test_separate.py -q
.............                                                            [100%]
13 passed in 12.36s
EXIT:0
$ python3 -m pytest -q
..............................s..................                        [100%]
48 passed, 1 skipped in 13.58s
EXIT:0
```

Exit codes 0 and 0; full suite 48 passed, 1 skipped, 0 failures.
