#!/usr/bin/env bash
# ci_smoke.sh — R-030 packaging smoke (stdlib+numpy only, no network).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pip install -e . --no-build-isolation -q 2>/dev/null || python3 -m pip install -e . -q
python3 -m mixer --help
python3 -m mixer synth --seed 1 --out /tmp/mixer-smoke
python3 -m mixer info /tmp/mixer-smoke/drums.wav
python3 -m mixer detect /tmp/mixer-smoke/bass.wav
python3 -m mixer synth --seed 1 --out /tmp/mixer-smoke2
diff /tmp/mixer-smoke/drums.wav /tmp/mixer-smoke2/drums.wav
python3 tools/manifest_gate.py --validate-only
python3 -c "import mixer; print('mixer', mixer.__version__)"
echo "ci_smoke OK"
