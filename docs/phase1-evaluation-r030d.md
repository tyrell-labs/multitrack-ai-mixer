# R-030d packaging evidence (local Linux, offline)

Scope: R-030 only. Local Linux, tiny smoke (2.0 s @ 22050 Hz).
Date: 2026-12-06. No network, no release, no tag, no PyPI/GitHub upload.
Native macOS / Windows NOT verified (no access to those runners here).

## Verdict: PASS locally on Linux for wheel + sidecar + install + CLI

Wheel builds, sidecar verifies, wheel installs, `mixer --help` prints usage,
`mixer synth` + `mixer info` run on a 2.0 s @ 22050 Hz fixture.
Fresh-venv creation itself FAILED on this host (missing `ensurepip`);
a documented `--target` fallback was used instead — venv success is
**not** claimed.

## 1. Wheel build + SHA256 sidecar

Commands (all offline):

```
python3 -m build --wheel --outdir dist
sha256sum dist/*.whl > dist/mixer-0.1.0-py3-none-any.whl.sha256
sha256sum -c dist/mixer-0.1.0-py3-none-any.whl.sha256
python3 -c "import hashlib; print(hashlib.sha256(open('dist/mixer-0.1.0-py3-none-any.whl','rb').read()).hexdigest())"
```

Results:

- `python3 -m build` exit code: 0 (isolated env: setuptools>=61; no network needed)
- Wheel: `dist/mixer-0.1.0-py3-none-any.whl`, size **22570 bytes**
- SHA256: `08b32798b7adb025784996d8da98da4d39008f65dcc029c11ca340c639042a21`
- Sidecar: `dist/mixer-0.1.0-py3-none-any.whl.sha256` (gitignored `dist/`)
  - Content: `08b32798b7adb025784996d8da98da4d39008f65dcc029c11ca340c639042a21  dist/mixer-0.1.0-py3-none-any.whl`
  - `sha256sum -c` exit code: 0 (`OK`)
  - Cross-checked with `hashlib.sha256` in Python — identical hash above.
- Wheel contents: `mixer/` package + `mixer-0.1.0.dist-info/` (METADATA + `entry_points.txt`
  with `mixer = mixer.__main__:main`), matching `pyproject.toml`
  (`name "mixer"`, `version "0.1.0"`, `dependencies ["numpy"]`,
  `[project.scripts] mixer = "mixer.__main__:main"`).

## 2. Fresh-venv smoke (fallback used — read honestly)

### 2a. Venv creation FAILED on this host

```
python3 -m venv /tmp/mixer-smoke-venv
```

Exit code: 1. Output (verbatim):

```
The virtual environment was not created successfully because ensurepip is not
available.  On Debian/Ubuntu systems, you need to install the python3-venv
package using the following command.

    apt install python3.12-venv

You may need to use sudo with that command.  After installing the python3-venv
package, recreate your virtual environment.

Failing command: /tmp/mixer-smoke-venv/bin/python3
```

The half-created venv had no `pip` (`/tmp/mixer-smoke-venv/bin/python -m pip --version`
→ `No module named pip`, exit 1). No `sudo apt` was run (offline constraint).
**No venv success is claimed.**

### 2b. Fallback: `--target` install + `PYTHONPATH` smoke (passed)

Commands:

```
rm -rf /tmp/mixer-smoke-venv /tmp/mixer-target
python3 -m pip install --no-index --no-deps --target /tmp/mixer-target dist/mixer-0.1.0-py3-none-any.whl
PYTHONPATH=/tmp/mixer-target /tmp/mixer-target/bin/mixer --help
PYTHONPATH=/tmp/mixer-target /tmp/mixer-target/bin/mixer synth --out /tmp/r030-fixture/session --sr 22050 --duration 2.0 --seed 42
PYTHONPATH=/tmp/mixer-target /tmp/mixer-target/bin/mixer info /tmp/r030-fixture/session/drums.wav
```

(`--no-index --no-deps` = fully offline; system `numpy` already present, so
dependency resolution was not exercised.)

Results:

- Install exit code: 0 — `Successfully installed mixer-0.1.0`;
  entry point present at `/tmp/mixer-target/bin/mixer` (plus `mixer/` and
  `mixer-0.1.0.dist-info/`).
- `mixer --help` exit code: 0 — prints usage with real subcommands
  `{synth,info,detect}` ("Phase-1 analysis core").
- `mixer synth --help` exit code: 0 — flags `--seed/--out/--sr/--duration`.
- `mixer synth --out /tmp/r030-fixture/session --sr 22050 --duration 2.0 --seed 42`
  exit code: 0 — produced 6 `.wav` stems (drums, bass, keys, pad, guitar-lead, bvox).
  Fixture verified with `wave`: each file 22050 Hz, 44100 frames = 2.0 s
  (pad.wav is 2-channel; others mono).
- `mixer info /tmp/r030-fixture/session/drums.wav` exit code: 0 — JSON with
  `sample_rate 22050`, `duration 2.0`, `channels 1` + descriptors.

Note: only real subcommands from `mixer --help` were used (`synth`, `info`);
there is no `mixer run` subcommand in this build.

## 3. Audit: formula/mixer.rb, .github/workflows/package.yml, README.md

Compared against `pyproject.toml` (`name "mixer"`, `version "0.1.0"`,
`requires-python ">=3.9"`, `dependencies ["numpy"]`,
`mixer = "mixer.__main__:main"`).

### `formula/mixer.rb` — accurate, no fix needed

- Documented as pure-Python wheel install (`virtualenv_install_with_resources`)
  into a Homebrew venv; no compiled binary claimed — correct.
- `version "0.1.0"` matches `pyproject.toml`.
- `depends_on "numpy"` matches `dependencies ["numpy"]`.
- `depends_on "python@3.12"` is stricter than `requires-python ">=3.9"`
  (3.12 satisfies >=3.9) — observation, not a bug.
- `url` / `sha256` are clearly marked `PLACEHOLDER-...` — no invented
  release URL or hash. Correct.
- Observation (not changed): `homepage "https://github.com/ELDON/multitrack-ai-mixer"`
  vs git remote `https://github.com/tyrell-labs/multitrack-ai-mixer.git`.
  `ELDON` is the creator per `BRIEF.md`; without network access the live
  homepage cannot be confirmed, so it was left as-is and **not** "fixed"
  by guessing.

### `.github/workflows/package.yml` — accurate, no fix needed

- Matrix covers macOS / Linux / Windows (`macos-14`, `ubuntu-22.04`,
  `windows-2022`, Python 3.9/3.12).
- Wheel build step mirrors the local `python -m build --wheel --outdir dist`.
- Checksums step (`hashlib.sha256`, `<hash>  <name>` sidecars) matches the
  local method; local `sha256sum` sidecar embeds the `dist/` path prefix,
  workflow writes bare filenames — both are valid `sha256sum -c` inputs.
- Fresh-venv smoke step creates a venv, installs the wheel, asserts the
  `mixer` entry point, runs `mixer --help` and a 2 s @ 22050 Hz
  `synth` + `info` — same smoke as §2b, but via a real venv on GitHub
  runners (which have `ensurepip`). YAML parses cleanly.
- Explicitly no publish/release/tag — matches the "no release" constraint.

### `README.md` Installing section — accurate, no fix needed

- `python3 -m pip install dist/*.whl` + `mixer --help` +
  `python -m mixer synth --seed 1 --duration 2 --sr 22050 --out /tmp/session`
  matches the real entry point and flags verified in §2b.
- States numpy is the only runtime dependency and `requires-python >= 3.9`
  — matches `pyproject.toml`. No fix needed.

No changes were made to `formula/mixer.rb`, `.github/workflows/package.yml`,
or `README.md` (no concrete bug found). `mixer/separate.py` and
`tests/test_separate.py` were not touched (other agent owns them).

## 4. What is NOT verified

- Fresh-venv install using `python3 -m venv` on this host (ensurepip missing;
  only the `--target` + `PYTHONPATH` fallback was verified — see §2a).
- Native macOS / Windows execution of the wheel, formula, or workflow
  (no access here; the workflow matrix covers them but has not been run locally).
- Homebrew formula (`brew install`) — placeholders not yet replaced; no release.
- No release published, no tag created.
