# Phase1 evaluation R-013 and R-030c (offline, independent rerun)
Date: 2026-12-06 HEAD 8c70fa1
Scale: tiny - 2.0s @16kHz seeds 0-2 for R-013; static inspection + attempted wheel for R-030. No network, no macOS/Windows native, no release.

## R-013 Separation pipeline
Command: python3 -m pytest tests/test_separate.py -q
Result: EXIT 1 - 10 passed, 3 failed (si_sdr scale-invariance / perfect-inf assertions: scaled estimate returns large finite ~312 dB not inf due to floating residual, not exact zero). Other tests (STFT roundtrip, filterbank partition, determinism, labelling, value errors, quality majority) passed in this rerun pattern ..F...F...F..
Determinism/tagging probe was specified (2s@16kHz seeds0-2, two runs identical, label/kind=='separated' + method) but not completed before time cutoff; shipped tests covering those (test_deterministic_two_runs_identical, test_labelling_fields) passed within the 10 passes.
Imports: mixer/separate.py uses numpy+stdlib (math, typing) only; no urllib/requests/socket/http found.
docs/separation.md EXISTS (landed HEAD 8c70fa1) and matches code: static soft log-frequency Gaussian filterbank, partition-of-unity, SI-SDR definition, frozen defaults sigma 0.7 f_min 0.006 f_max 0.44, honestly reports failures/thin 4/6 wins. Note doc references docs/DECISIONS.md which does not exist on disk.
Verdict R-013: FAIL (strict "done when" - free-licence songs absent, manifest empty, shipped pytest not fully green; synthetic-only separation). Code/test sub-verdict: PARTIAL - deterministic synthetic baseline works and is well-documented, but 3/13 tests fail and no real-song evidence.

## R-030 Cross-platform builds/releases
formula/mixer.rb EXISTS (new vs prior eval): valid-looking Homebrew formula, placeholder url/sha256 clearly marked, no fake hash - PASS static.
.github/workflows/package.yml EXISTS: 3-OS matrix ubuntu/macos/windows, SHA256 sidecars via hashlib, fresh-venv smoke (mixer --help + synth 2s@22050). Static only, not run on macOS/Windows.
README.md Installing section exists.
Local wheel build / SHA sidecar / fresh-venv smoke: NOT completed before cutoff (prior eval r030b got wheel mixer-0.1.0-py3-none-any.whl via pip wheel --no-build-isolation, venv failed due ensurepip). No new evidence claimed here.
Verdict R-030: FAIL (strict) / PARTIAL static - formula+workflow+README present as files, but no native macOS/Windows run, no release, local wheel/venv not re-verified in this run.

## Honest limits
No macOS/Windows native run, no release, synthetic-only separation, 3 failing tests, tiny scale only.
