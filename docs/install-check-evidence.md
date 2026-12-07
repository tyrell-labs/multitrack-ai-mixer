# Install check and CLI smoke test evidence

Scope: R-030 and R-044 support (release wheel installs and runs). Evaluator: install-check-verify. No CI triggered, no release requested.

## 1. Wheel install check

Command (from repo root):
```
bash release/install_check.sh release/assets/mixer-0.1.1-py3-none-any.whl
```
Exit code: **0**
Output:
```
imported from /tmp/tmp.SPOo5EeGYr/site/mixer/__init__.py
install check passed: mixer-0.1.1-py3-none-any.whl
```
Verdict: **PASS**

## 2. CLI end-to-end smoke test (5 s, 16 kHz)

Temp dir: `/tmp/tmp.LFUyHGnhpn`

```
python3 -m mixer synth --seed 7 --out /tmp/tmp.LFUyHGnhpn/stems --sr 16000 --duration 5
```
Exit code: **0**

```
python3 -m mixer run --stems /tmp/tmp.LFUyHGnhpn/stems --out /tmp/tmp.LFUyHGnhpn/out --sr 16000
```
Exit code: **0**

Output files present in `/tmp/tmp.LFUyHGnhpn/out`: `mix.wav`, `master.wav`, `mix-plan.json` (4152 B), `mix-plan.md` (2545 B). Verdict for file presence: **PASS**

## 3. Loudness / peak measurement

Tool: `python3 docs/real-music/measure.py <wav> --json` (existing repo tool, BS.1770-style gated loudness and 4x oversampled true peak).

| File | Integrated LUFS | True peak dBTP | Sample peak dBFS | Check | Verdict |
|---|---|---|---|---|---|
| master.wav | -14.00 | -1.52 | -1.53 | -14 LUFS ±1 and TP ≤ -1 dBTP (R-target from BRIEF/REQUIREMENTS) | **PASS** |
| mix.wav | -15.17 | -0.97 | -1.00 | No clipping (REQUIREMENTS.md line 30): sample peak -1.00 dBFS, below 0 dBFS | **PASS** |

Notes:
- The measure tool reports `lufs_ok`/`dbtp_ok` = false for mix.wav because it compares against the master targets. The mix is not required to sit at -14 LUFS. The mix requirement is no clipping (REQUIREMENTS.md line 30); sample peak -1.00 dBFS satisfies it.
- The mix true peak (-0.97 dBTP) is above -1 dBTP. The -1 dBTP ceiling is stated for the master (REQUIREMENTS.md line 30), so it is not applied to the mix.
- mix-plan.md header confirms: master target -14.0 LUFS, max true peak -1.0 dBTP, sr 16000. Its own loudness estimate is labelled "k-weighting-lite, not BS.1770 gated", so it is not the measurement reference; the measure.py numbers above are.
- mix-plan.json parses as valid JSON (4152 B); mix-plan.md 2545 B.

## Notes on repo state

- At the time of this check, `git status` also showed pre-existing uncommitted changes to `REQUIREMENTS.md` and `requirements/requirements.json`. I did not modify them.

## Overall verdict

**PASS** at small scale (5 s, 16 kHz). Full-size confirmation was not run (not requested for this check).
