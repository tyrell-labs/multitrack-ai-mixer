#!/usr/bin/env bash
# R-046 CLI-only stranger walkthrough (no browser UI, no Web Audio).
# Usage: bash docs/usability/walkthrough.sh   (run from repo root)
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
CAP="$REPO/docs/usability/captures"; mkdir -p "$CAP"
W="$(mktemp -d /tmp/ux_walk.XXXX)"; cd "$W"
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"
step(){ echo "\$ $1" > "$CAP/$2.txt"; }
run(){ # run "<cmd>" <capname>
  echo "\$ $1" > "$CAP/$2.txt"; eval "$1" >> "$CAP/$2.txt" 2>&1; echo "[exit $?]" >> "$CAP/$2.txt"; }
# (a) fixture: 2 s, 22050 Hz synthetic session, keep 2 stems
run "python3 -m mixer synth --seed 1 --out session --sr 22050 --duration 2 | head -c 400" 01_synth
mkdir stems && cp session/drums.wav session/bass.wav stems/
run "ls stems && python3 -c \"import wave;w=wave.open('stems/drums.wav');print('drums.wav', w.getframerate(),'Hz', w.getnframes()/w.getframerate(),'s')\"" 01b_fixture
# (b) run
run "python3 -m mixer run --stems stems --out out --sr 22050 && ls -la out" 02_run
# (c) report
run "python3 -m mixer report --plan out/mix-plan.json --out report.html && ls -la report.html" 03_report
# (d) grep check on HTML (no browser)
run "grep -c '<script' report.html; grep -c 'http' report.html; grep -o '<h[12][^<]*' report.html; grep -o 'drums.wav' report.html | head -1" 04_html_grep
# (e) set + edit plan and re-run (chain gain_db edit)
run "python3 -m mixer set --track drums --gain-db -3" 05a_set
cp out/mix-plan.json before.json
python3 - <<'PY'
import json
p=json.load(open('out/mix-plan.json'))
for t in p['tracks']:
    if t['name']=='drums': t['chain']['gain_db']=-6.0
json.dump(p,open('edited.json','w'),indent=2)
PY
run "python3 -m mixer run --stems stems --out out2 --sr 22050 --plan edited.json && python3 -m mixer report --plan out2/mix-plan.json --out report2.html" 05b_edit_rerun
run "python3 -c \"import wave,numpy as np;r=lambda f:(lambda d:20*np.log10(np.sqrt((d**2).mean())/32768+1e-12))(np.frombuffer(wave.open(f).readframes(wave.open(f).getnframes()),dtype=np.int16).astype(float));print('mix.wav RMS dBFS before %.2f after %.2f'%(r('out/mix.wav'),r('out2/mix.wav')))\"" 05c_effect
cp out/mix-plan.json "$CAP/mix-plan.before.json" 2>/dev/null
cp out2/mix-plan.json "$CAP/mix-plan.after-chain-edit.json" 2>/dev/null
cp report.html "$CAP/report.before.html"; cp report2.html "$CAP/report.after-chain-edit.html"
# Negative finding: top-level track gain_db edit is saved but not applied
run "python3 - <<'PY'
import json,subprocess
p=json.load(open('out/mix-plan.json'))
for t in p['tracks']:
    if t['name']=='drums': t['gain_db']=-6.0
json.dump(p,open('edited-toplevel.json','w'),indent=2)
PY
python3 -m mixer run --stems stems --out out4 --sr 22050 --plan edited-toplevel.json && sha256sum out/mix.wav out4/mix.wav" 06_toplevel_gain_negative
echo "workdir: $W" > "$CAP/00_workdir.txt"
echo done
