# R-030 — Cross-platform packaging: platforms summary

Date: 2026-12-06. Scope: R-030 only. This file is the close-out summary for
the packaging increment. It describes what exists in the repo today, what
was verified locally on Linux, and what has **not** been verified or done.
It makes no release claims.

## 1. What `.github/workflows/package.yml` does

Workflow: **Package** (`name: Package`), runs on every push to `main` and on
manual `workflow_dispatch`. Permissions are `contents: read`; the default
shell is `bash` on every leg. It deliberately does **not** publish, release,
tag, or upload to PyPI / GitHub Releases, and creates no permanent download
URL.

Single job `package`, one matrix leg per OS × one Python:

| Leg | Runner | Python |
| --- | ------ | ------ |
| Linux | `ubuntu-latest` | 3.11 |
| macOS | `macos-latest` | 3.11 |
| Windows | `windows-latest` | 3.11 |

`fail-fast: false`, so one OS failing does not cancel the others. A green
leg on one OS proves nothing about the other two — each leg must actually
run on its native runner to count as evidence for that OS.

### Steps (per leg, in order)

1. **Check out** the repository (`actions/checkout@v4`).
2. **Set up Python** 3.11 (`actions/setup-python@v5`). Python 3.11 satisfies
   `pyproject.toml`'s `requires-python ">=3.9"`. (An earlier audit note in
   `docs/phase1-evaluation-r030d.md` §3 mentioned 3.9/3.12 runners; the
   workflow as committed uses a single `"3.11"` entry — this summary
   describes the file as it is, not as audited.)
3. **Build wheel and sdist**: `pip install --upgrade pip build`, then
   `python -m build --wheel --sdist --outdir dist`, `ls -la dist`.
   The package is pure Python + numpy, so the wheel is the universal
   `py3-none-any` wheel (`mixer-0.1.0-py3-none-any.whl` at version 0.1.0)
   plus an sdist. There is no compiled / platform-specific wheel.
4. **Wrap wheel in a per-platform bundle**: a stdlib-only Python heredoc
   picks the (single) wheel from `dist/`, tags it with the runner OS
   (`RUNNER_OS`, falling back to `platform.system()`), and writes
   `dist/mixer-<os>-py<python_version>-bundle.zip` containing the wheel
   plus a `BUNDLE-README.txt`. The README states explicitly that there is
   **no standalone binary** in the bundle, that numpy is the only runtime
   dependency, and that Homebrew / native-binary releases are follow-ups.
   "Per-platform" here means only that the bundle *filename* carries the
   runner OS tag — the payload is the same universal wheel on every leg.
5. **Generate SHA-256 checksum sidecars**: for every `dist/*.whl` and
   `dist/*.zip`, a stdlib `hashlib.sha256` heredoc writes
   `<file>.sha256` in the form `<hex>  <bare-filename>`, compatible with
   `sha256sum -c`.
6. **Install wheel into a clean env and smoke it**: a stdlib Python heredoc
   creates a fresh venv in a temp dir (`python -m venv`, falling back to
   `python -m virtualenv` if `venv` fails — e.g. hosts without
   `ensurepip`), installs the wheel into it with pip, asserts the installed
   `mixer` entry point exists (`mixer.exe` on Windows), runs
   `mixer --help`, then `python -m mixer synth --seed 1 --duration 2
   --sr 22050 --out <tmp>/session`, asserts `.wav` files were produced,
   and runs `python -m mixer info <first-wav>`. Any failure fails the leg.
7. **Upload artifacts** (`actions/upload-artifact@v4`):
   `dist/*.whl`, `dist/*.zip`, `dist/*.sha256` for 30 days, named
   `mixer-<os>-py<python>-bundle`, with `if-no-files-found: error`.

Categories at a glance: 3-OS native matrix (ubuntu / macos / windows) ·
wheel + sdist · per-platform zip bundle with no-binary README · SHA-256
sidecars for wheel and bundle · fresh-venv install + CLI smoke ·
artifact upload of bundle + wheel + checksums.

## 2. What `formula/mixer.rb` + `scripts/stamp_formula.py` do

### `formula/mixer.rb`

A Homebrew formula for the `mixer` package, kept **uninstalled / unstamped**
until a tagged release exists. Key facts:

- Pure-Python install: `virtualenv_install_with_resources`, depending on
  `python@3.12` and `numpy` (matching `pyproject.toml`: name `mixer`,
  version `0.1.0`, dependencies `["numpy"]`, console script
  `mixer = "mixer.__main__:main"`). No compiled binary is claimed.
- `version "0.1.0"` matches `pyproject.toml`.
- `url` and `sha256` are currently `PLACEHOLDER-...` values — no invented
  release URL or hash. The header comments say so explicitly and point at
  `scripts/stamp_formula.py`.
- `homepage` is `https://github.com/ELDON/multitrack-ai-mixer` (the creator
  per `BRIEF.md`); the git remote is
  `https://github.com/tyrell-labs/multitrack-ai-mixer.git`. Without
  network access the live homepage cannot be confirmed, so it was left
  as-is — not "fixed" by guessing (see `docs/phase1-evaluation-r030d.md` §3).

### `scripts/stamp_formula.py`

Stdlib-only release helper that fills in the three stamped fields in a
Homebrew formula. It **always refuses to run in place**: it requires an
explicit `--formula PATH` argument, so the real `formula/mixer.rb` can only
be stamped by passing it deliberately, and the normal workflow is to stamp
a copy and diff it first.

- Accepts `--version`, `--url`, `--sha256` (64 hex chars) flags, or a JSON
  file with `version` / `url` / `sha256` keys.
- Validates `sha256` as 64 hex digits and `url` as `https://...`; rejects
  anything else with exit code 2 and leaves the file untouched.
- Replaces `PLACEHOLDER-VERSION` / `PLACEHOLDER-URL-RELEASE-WHEEL` /
  `PLACEHOLDER-SHA256-WHEEL` line-by-line; fails (exit 2) if any token is
  missing, i.e. if the formula was already stamped — a double-stamp is
  rejected rather than silently overwriting.
- `--check` prints the would-be diff; without `--check` it writes the
  stamped file in place at the given path.
- Uses `pathlib` throughout (no `os.path`), so it runs cross-platform.

## 3. Stamper test (this close-out, copy in `/tmp` only)

The real `formula/mixer.rb` was **never** stamped. Test procedure:

```
cp formula/mixer.rb /tmp/mixer.rb
python3 scripts/stamp_formula.py --version 9.9.9-test \
    --url https://example.invalid/mixer-9.9.9-test-py3-none-any.whl \
    --sha256 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef \
    --formula /tmp/mixer.rb
```

Result: **PASS**.

- Exit code 0, message `stamped /tmp/mixer.rb: version=9.9.9-test
  sha256=0123456789ab...`.
- After stamping, `/tmp/mixer.rb` contains `version "9.9.9-test"`, the
  dummy `url`, and the dummy `sha256`; **no `PLACEHOLDER-*` token remains**
  in the stamped fields. (Header *comments* still mention `TO_BE_STAMPED`
  generically — that is documentation text, not a stamp token.)
- Negative checks also passed: re-running the stamper on the already
  stamped copy exits 2 (tokens missing); an invalid `--sha256 DEADBEEF`
  exits 2; `--check` exits 0 and leaves the file's placeholders intact.
- `ruby -c` could **not** be run: `ruby` is not installed on this host
  (`which ruby` finds nothing). The stamped copy was therefore verified by
  token/field inspection only, not by a Ruby syntax check. No syntax
  change was introduced by the stamper (it only substitutes the three
  string values), but Ruby validity of the stamped file is **not claimed**.
- Original `formula/mixer.rb` untouched: SHA-256 unchanged
  (`cacd5ea9...baa6f` before and after), `PLACEHOLDER-*` tokens still
  present.
- No bug was found in `scripts/stamp_formula.py`, so it was not modified.

## 4. Local Linux evidence (from `docs/phase1-evaluation-r030d.md`)

Full detail in `docs/phase1-evaluation-r030d.md` (R-030d audit, 2026-12-06,
offline, 2.0 s @ 22050 Hz smoke; no network, no release, no tag, no
PyPI/GitHub upload). Honest summary:

**Passed locally on Linux:**

- `python3 -m build --wheel` exits 0; wheel
  `dist/mixer-0.1.0-py3-none-any.whl` (22570 bytes), SHA-256
  `08b32798...042a21`.
- `sha256sum -c` on the sidecar exits 0 (`OK`), cross-checked with
  Python `hashlib.sha256` — identical hash.
- Offline install via `pip install --no-index --no-deps --target
  /tmp/mixer-target` exits 0; `mixer --help`, `mixer synth` (6 stems,
  22050 Hz, 2.0 s) and `mixer info` all exit 0. System numpy was already
  present, so dependency resolution was **not** exercised.
- `formula/mixer.rb`, `.github/workflows/package.yml` and `README.md`
  were audited against `pyproject.toml` and found accurate; no fixes
  needed. (Note: that audit described the workflow matrix as Python
  3.9/3.12; the committed workflow uses 3.11 only — see §1.)

**Failed locally on Linux (recorded honestly):**

- Fresh-venv creation **FAILED** on this host:
  `python3 -m venv /tmp/mixer-smoke-venv` exits 1 because `ensurepip` is
  not available (`apt install python3.12-venv` would be needed; not run,
  offline constraint). The half-created venv had no `pip`. The
  `--target` + `PYTHONPATH` fallback above was used instead. **No
  fresh-venv success is claimed for this host.**

**Garbled-text check (this close-out):** `formula/mixer.rb` and
`.github/workflows/package.yml` were scanned for replacement characters
(U+FFFD), mojibake (`Ã`/`Â`/`â€`), control characters, trailing
whitespace and tabs. `formula/mixer.rb`: clean (pure ASCII, no issues).
`package.yml`: clean apart from two intentional em-dashes (U+2014) in
comments/README text, which are valid UTF-8, not mojibake. The YAML also
parses cleanly (`yaml.safe_load`). **No garbled text was found in either
file, so neither was modified.**

## 5. What remains (not done — do not claim these)

- **Native CI runs on macOS / Windows runners.** The workflow matrix is
  configured, but it has not been run here (no access to those runners).
  A green Linux leg does not prove macOS/Windows. The workflow's own
  header says the same.
- **Homebrew tap / `brew install`.** The formula still carries
  `PLACEHOLDER-*` url/sha256 until a tagged release wheel exists; it has
  not been installed via Homebrew anywhere.
- **User release approval.** Per `BRIEF.md`, releases need the user's
  approval. No release has been published, no tag created, and nothing
  uploaded to PyPI or GitHub Releases.
- **Fresh-venv smoke on this host.** Still blocked by missing
  `ensurepip`; the workflow's `venv`→`virtualenv` fallback is designed
  for the GitHub runners, which do provide `ensurepip`, but that path
  has not been exercised locally.
- **Ruby syntax check of the stamped formula.** `ruby` is unavailable on
  this host; the stamper test in §3 verified token replacement only.

## 6. Files

- `.github/workflows/package.yml` — packaging workflow (described in §1;
  not modified in this close-out).
- `formula/mixer.rb` — Homebrew formula template (described in §2; not
  modified in this close-out — no garbled text, no bug found).
- `scripts/stamp_formula.py` — formula stamper (tested on a `/tmp` copy
  in §3; not modified — no bug found).
- `docs/phase1-evaluation-r030d.md` — local Linux evidence (§4).
- `docs/phase-1-platforms.md` — this file.
