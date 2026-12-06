# Phase1 evaluation — R-015, R-030b (independent, offline tiny fixtures)

- Tester: PHASE1-VERIFY. No product-code edits (mixer/, data/, tools/, tests/). Fixtures in /tmp only.
- Date/HEAD: Linux Python 3.12.3, pytest 9.2.0, checked Dec 2026 on disk.
- Scale: tiny — 2s@16kHz probe (seeds 0-2) + shipped pytest (8s@22050, 30 sessions). No full-size/network run.

## R-015 Instrument detection — VERIFIED

### Exact commands / raw output
```
$ python3 -m pytest tests/test_detect.py -q
.  [100%]  1 passed in 3.92s  EXIT:0
$ python3 -m pytest tests/test_detect.py -q -s
accuracy 180/180 = 1.000  per-instrument: {'drums':[30,30],'bass':[30,30],'keys':[30,30],'pad':[30,30],'guitar-lead':[30,30],'bvox':[30,30]}
.  1 passed in 3.87s
```
Gate in task: >=153/180 (0.85). Result 180/180 passes.

### Tiny probe (fixture /tmp/probe_r015.py, generated in /tmp via mixer/synth+loader+detect)
```
$ python3 /tmp/probe_r015.py
seed=0..2, all 18 stems correct, conf drums/pad 1.0, others 0.65-0.97
PROBE accuracy 18/18 = 1.000 (gate 0.85 => >=16)
per-class: {'bass':[3,3],'bvox':[3,3],'drums':[3,3],'guitar-lead':[3,3],'keys':[3,3],'pad':[3,3]}
```
6 classes present, 3/3 each.

### Verdict
- Shipped test still passes after detect-fix7: YES, independently rerun 180/180 matches builder claim (builder claim itself not evidence).
- Archetype non-generalisation disclaimer present: YES — docs/ARCHETYPES.md line 1 title + blockquote "tuned to synthetic archetypes ... does NOT generalise to real recordings", repeated in mixer/detect.py header and docs/phase1-contract.md (grep confirmed).

## R-030 Cross-platform — NOT VERIFIED (failed static checks c; other items met as static file)

Read .github/workflows/package.yml fully (152 lines). Checks:
- (a) SHA-256 checksums: MET (static) — step "Generate SHA-256 checksum sidecars" hashlib.sha256 on dist/*.whl+*.zip, writes *.sha256, upload step includes them.
- (b) Fresh venv install + entry point: MET (static) — step "Install wheel into clean env and smoke it": venv, pip install wheel, assert mixer/mixer.exe exists, `mixer --help`, `python -m mixer synth --seed 1 --duration 2 --sr 22050`, `info`. NOT executed in CI here (no network/runner).
- (c) Homebrew formula/mixer.rb: MISSING — `ls /work/formula: No such file`, find *.rb none. Workflow header itself states "no Homebrew formula (follow-up)". This is required by R-030 done-when ("Homebrew formula"), so overall R-030 FAILS.
- (d) Matrix/action refs/packaging job (static): MET as file — matrix os [ubuntu-latest,macos-latest,windows-latest] x python ["3.11"], actions/checkout@v4, actions/setup-python@v5, actions/upload-artifact@v4, single job `package`, no publish/release. Only Python 3.11 in matrix (requires-python >=3.9, so 3.9/3.10/3.12 not covered). Native macOS/Windows legs NOT run, so not evidence.

### Local offline wheel build
```
$ rm -rf /tmp/wheels; python3 -m pip wheel . -w /tmp/wheels --no-deps --no-build-isolation
Created wheel: mixer-0.1.0-py3-none-any.whl size=15391 sha256=c58744e... EXIT:0
$ sha256 in /tmp/wheels: c58744e7b8932fbd7b1a11d87fcc53be35ce9a2bdcb7c3247778c5acbd9a48da
Wheel contents: mixer/{__init__,__main__,descriptors,detect,loader,synth}.py + entry_points mixer=mixer.__main__:main, Requires-Dist numpy, Requires-Python >=3.9. No .sha256 sidecar produced locally (workflow generates it, pip wheel does not).
Fresh venv smoke: FAILED locally — `python3 -m venv` fails: ensurepip not available (apt install python3.12-venv needed). So local venv entry-point check NOT verified; isolated build (pip build isolation) not tried offline — would need network to fetch setuptools>=61, stated honestly.
```

## Honest limits (NOT verified)
- Real recordings / real-instrument accuracy (R-011 data absent; disclaimer applies).
- Other OSes (macOS/Windows native runners), other Python versions, all building beyond Linux local wheel.
- Network releases, PyPI/GitHub Release, brew install, checksums for released artifacts.
- Probe is tiny (18 stems, 2s@16kHz) — proves pipeline, not full generalisation; shipped test is 180 synthetic stems only.

## Verdicts
- R-015: PASS/verified (180/180 shipped + 18/18 tiny probe, disclaimer present).
- R-030: FAIL (c missing Homebrew formula; also no CI native evidence). (a),(b),(d) met as static workflow only.
